from __future__ import annotations

import unittest
from unittest import mock

from pdfreplace import replacer


class BuildInsertRectTest(unittest.TestCase):
    def test_build_insert_rect_left_justified_expands_right_and_bottom(self) -> None:
        page = mock.Mock()
        page.rect = replacer.pymupdf.Rect(0, 0, 612, 792)
        rect = replacer.pymupdf.Rect(100, 200, 180, 220)

        insert_rect = replacer.build_insert_rect(page, rect, padding=0, justification="left")

        self.assertEqual(insert_rect, replacer.pymupdf.Rect(100, 200, 612, 792))

    def test_build_insert_rect_right_justified_expands_left_and_bottom(self) -> None:
        page = mock.Mock()
        page.rect = replacer.pymupdf.Rect(0, 0, 612, 792)
        rect = replacer.pymupdf.Rect(100, 200, 180, 220)

        insert_rect = replacer.build_insert_rect(page, rect, padding=0, justification="right")

        self.assertEqual(insert_rect, replacer.pymupdf.Rect(0, 200, 180, 792))

    def test_build_insert_rect_applies_padding(self) -> None:
        page = mock.Mock()
        page.rect = replacer.pymupdf.Rect(0, 0, 612, 792)
        rect = replacer.pymupdf.Rect(100, 200, 180, 220)

        insert_rect = replacer.build_insert_rect(page, rect, padding=2, justification="left")

        self.assertEqual(insert_rect, replacer.pymupdf.Rect(102, 202, 610, 790))


class ColorAndAlignmentTest(unittest.TestCase):
    def test_color_int_to_rgb_converts_pdf_color_int(self) -> None:
        self.assertEqual(replacer.color_int_to_rgb(0x767171), (118 / 255, 113 / 255, 113 / 255))

    def test_color_int_to_rgb_returns_none_for_missing_value(self) -> None:
        self.assertIsNone(replacer.color_int_to_rgb(None))

    def test_alignment_for_justification(self) -> None:
        self.assertEqual(replacer.alignment_for_justification("left"), 0)
        self.assertEqual(replacer.alignment_for_justification("right"), 2)


if __name__ == "__main__":
    unittest.main()
