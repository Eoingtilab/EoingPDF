import sys
from pathlib import Path

import pymupdf as pdf
from PySide6.QtCore import Qt
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from eoingpdf.printing import print_pdf
from eoingpdf.viewer import PdfViewer


def make_pdf(path):
    with pdf.open() as document:
        for color in ((1, 0, 0), (0, 0, 1), (0, 0.7, 0)):
            page = document.new_page(width=300, height=400)
            page.draw_rect(page.rect, color=color, fill=color)
        document.save(path)


def test_print_selected_page_to_pdf(tmp_path):
    source, output = tmp_path / 'source.pdf', tmp_path / 'printed.pdf'
    make_pdf(source)
    printer = QPrinter(QPrinter.HighResolution)
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(str(output))
    printer.setPrintRange(QPrinter.PageRange)
    printer.setFromTo(2, 2)
    print_pdf(source, '', printer)
    with pdf.open(output) as printed:
        assert printed.page_count == 1
        page = printed[0].get_pixmap(matrix=pdf.Matrix(.2, .2), alpha=False)
        center = page.pixel(page.width // 2, page.height // 2)
        assert center[2] > 200 and center[0] < 40


def test_print_menu_and_shortcut_use_same_action(tmp_path, monkeypatch):
    source = tmp_path / 'source.pdf'
    make_pdf(source)
    calls = []
    monkeypatch.setattr(PdfViewer, 'print_document', lambda self: calls.append(self))
    monkeypatch.setattr('eoingpdf.license_ui.ensure_license', lambda *_: True)
    monkeypatch.setattr('eoingpdf.viewer.QMessageBox.question', lambda *_: QMessageBox.Discard)
    viewer = PdfViewer(source)
    try:
        viewer.show()
        viewer.activateWindow()
        QApplication.processEvents()
        assert viewer.print_button.menu().actions()[0] is viewer.print_action
        viewer.print_action.trigger()
        QTest.keyClick(viewer, Qt.Key_P, Qt.ControlModifier)
        QApplication.processEvents()
        assert calls == [viewer, viewer]
    finally:
        viewer.close()


def test_print_uses_unsaved_page_order_without_changing_draft(tmp_path, monkeypatch):
    source = tmp_path / 'source.pdf'
    make_pdf(source)
    monkeypatch.setattr('eoingpdf.license_ui.ensure_license', lambda *_: True)
    monkeypatch.setattr('eoingpdf.viewer.QMessageBox.question', lambda *_: QMessageBox.Discard)
    class AcceptedDialog:
        def __init__(self, *_): pass
        def setWindowTitle(self, *_): pass
        def setMinMax(self, *_): pass
        def setFromTo(self, *_): pass
        def setOption(self, *_): pass
        def exec(self): return QDialog.Accepted
    monkeypatch.setattr('PySide6.QtPrintSupport.QPrintDialog', AcceptedDialog)
    observed = []
    def capture(path, password, _printer):
        with pdf.open(path) as document:
            pix = document[0].get_pixmap(matrix=pdf.Matrix(.1, .1), alpha=False)
            observed.append(pix.pixel(pix.width // 2, pix.height // 2))
    monkeypatch.setattr('eoingpdf.printing.print_pdf', capture)
    viewer = PdfViewer(source)
    try:
        viewer.pages = [1, 0, 2]
        before = viewer.capture_edit_state()
        viewer.print_document()
        assert observed and observed[0][2] > 200 and observed[0][0] < 40
        assert viewer.capture_edit_state() == before
    finally:
        viewer.close()
