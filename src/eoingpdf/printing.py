"""Print the current PDF through the system printer dialog and print engine."""
import math

import pymupdf as pdf
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtPrintSupport import QPrinter

from .core import open_pdf
from .localization import tr


def print_pdf(path, password, printer):
    """Render one page at a time, including PDF annotations and form values."""
    with open_pdf(path, password) as document:
        ranges = printer.pageRanges()
        if not ranges.isEmpty():
            pages = [index for index in range(document.page_count) if ranges.contains(index + 1)]
        elif printer.printRange() == QPrinter.PageRange:
            first = max(1, printer.fromPage())
            last = min(document.page_count, printer.toPage() or document.page_count)
            pages = list(range(first - 1, last))
        else:
            pages = list(range(document.page_count))
        if not pages:
            raise ValueError(tr('인쇄할 페이지가 없습니다. 페이지 범위를 확인해 주세요.'))
        if printer.pageOrder() == QPrinter.LastPageFirst:
            pages.reverse()
        painter = QPainter()
        if not painter.begin(printer):
            raise RuntimeError(tr('프린터를 열 수 없습니다. 프린터 상태를 확인해 주세요.'))
        try:
            for position, index in enumerate(pages):
                if position and not printer.newPage():
                    raise RuntimeError(tr('인쇄 페이지를 시작할 수 없습니다.'))
                page = document[index]
                # Limit memory and still provide 200 DPI source images for high-resolution printers.
                scale = min(200 / 72, math.sqrt(24_000_000 / (page.rect.width * page.rect.height)))
                pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csRGB, alpha=False, annots=True)
                image = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888).copy()
                bounds = painter.viewport()
                factor = min(bounds.width() / image.width(), bounds.height() / image.height())
                width, height = image.width() * factor, image.height() * factor
                target = QRectF((bounds.width() - width) / 2, (bounds.height() - height) / 2, width, height)
                painter.drawImage(target, image)
        finally:
            painter.end()
