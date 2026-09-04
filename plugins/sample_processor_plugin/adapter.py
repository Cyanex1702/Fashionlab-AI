"""Educational control-processor plugin."""

from PIL import ImageFilter, ImageOps

from fashionlab.core.images import load_image
from fashionlab.sdk import ControlImageResult, ControlType, ProcessorAvailability


class SampleEdgeProcessor:
    id = "sample-processor-plugin"
    type = ControlType.EDGE

    def availability(self):
        return ProcessorAvailability(True)

    def process(self, image):
        source = load_image(image, mode="RGB").image
        edge = ImageOps.autocontrast(
            ImageOps.grayscale(source).filter(ImageFilter.FIND_EDGES)
        ).convert("RGB")
        return ControlImageResult(self.type, edge, self.id, {"sample_plugin": True})
