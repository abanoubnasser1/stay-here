"""Real-world dimensions of each iPhone, so the window can match the physical device."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    name: str
    body_w: float  # millimetres
    body_h: float
    px_w: int
    px_h: int
    ppi: int
    corner: float  # screen corner radius, millimetres
    cutout: str  # "island", "notch", "notch-wide" or "home"

    @property
    def screen_w(self) -> float:
        return self.px_w / self.ppi * 25.4

    @property
    def screen_h(self) -> float:
        return self.px_h / self.ppi * 25.4


_M = Model
MODELS: dict[str, Model] = {
    "iPhone11,2": _M("iPhone XS", 70.9, 143.6, 1125, 2436, 458, 6.5, "notch-wide"),
    "iPhone11,4": _M("iPhone XS Max", 77.4, 157.5, 1242, 2688, 458, 6.5, "notch-wide"),
    "iPhone11,6": _M("iPhone XS Max", 77.4, 157.5, 1242, 2688, 458, 6.5, "notch-wide"),
    "iPhone11,8": _M("iPhone XR", 75.7, 150.9, 828, 1792, 326, 6.5, "notch-wide"),
    "iPhone12,1": _M("iPhone 11", 75.7, 150.9, 828, 1792, 326, 6.5, "notch-wide"),
    "iPhone12,3": _M("iPhone 11 Pro", 71.4, 144.0, 1125, 2436, 458, 6.5, "notch-wide"),
    "iPhone12,5": _M("iPhone 11 Pro Max", 77.8, 158.0, 1242, 2688, 458, 6.5, "notch-wide"),
    "iPhone12,8": _M("iPhone SE (2nd gen)", 67.3, 138.4, 750, 1334, 326, 0.0, "home"),
    "iPhone13,1": _M("iPhone 12 mini", 64.2, 131.5, 1080, 2340, 476, 7.0, "notch-wide"),
    "iPhone13,2": _M("iPhone 12", 71.5, 146.7, 1170, 2532, 460, 7.8, "notch-wide"),
    "iPhone13,3": _M("iPhone 12 Pro", 71.5, 146.7, 1170, 2532, 460, 7.8, "notch-wide"),
    "iPhone13,4": _M("iPhone 12 Pro Max", 78.1, 160.8, 1284, 2778, 458, 8.9, "notch-wide"),
    "iPhone14,2": _M("iPhone 13 Pro", 71.5, 146.7, 1170, 2532, 460, 7.8, "notch"),
    "iPhone14,3": _M("iPhone 13 Pro Max", 78.1, 160.8, 1284, 2778, 458, 8.9, "notch"),
    "iPhone14,4": _M("iPhone 13 mini", 64.2, 131.5, 1080, 2340, 476, 7.0, "notch"),
    "iPhone14,5": _M("iPhone 13", 71.5, 146.7, 1170, 2532, 460, 7.8, "notch"),
    "iPhone14,6": _M("iPhone SE (3rd gen)", 67.3, 138.4, 750, 1334, 326, 0.0, "home"),
    "iPhone14,7": _M("iPhone 14", 71.5, 146.7, 1170, 2532, 460, 7.8, "notch"),
    "iPhone14,8": _M("iPhone 14 Plus", 78.1, 160.8, 1284, 2778, 458, 8.9, "notch"),
    "iPhone15,2": _M("iPhone 14 Pro", 71.5, 147.5, 1179, 2556, 460, 9.1, "island"),
    "iPhone15,3": _M("iPhone 14 Pro Max", 77.6, 160.7, 1290, 2796, 460, 9.1, "island"),
    "iPhone15,4": _M("iPhone 15", 71.6, 147.6, 1179, 2556, 460, 9.1, "island"),
    "iPhone15,5": _M("iPhone 15 Plus", 77.8, 160.9, 1290, 2796, 460, 9.1, "island"),
    "iPhone16,1": _M("iPhone 15 Pro", 70.6, 146.6, 1179, 2556, 460, 9.1, "island"),
    "iPhone16,2": _M("iPhone 15 Pro Max", 76.7, 159.9, 1290, 2796, 460, 9.1, "island"),
    "iPhone17,1": _M("iPhone 16 Pro", 71.5, 149.6, 1206, 2622, 460, 10.3, "island"),
    "iPhone17,2": _M("iPhone 16 Pro Max", 77.6, 163.0, 1320, 2868, 460, 10.3, "island"),
    "iPhone17,3": _M("iPhone 16", 71.6, 147.6, 1179, 2556, 460, 9.1, "island"),
    "iPhone17,4": _M("iPhone 16 Plus", 77.8, 160.9, 1290, 2796, 460, 9.1, "island"),
    "iPhone17,5": _M("iPhone 16e", 71.5, 146.7, 1170, 2532, 460, 7.8, "notch"),
    "iPhone18,1": _M("iPhone 17 Pro", 71.9, 150.0, 1206, 2622, 460, 10.3, "island"),
    "iPhone18,2": _M("iPhone 17 Pro Max", 78.0, 163.4, 1320, 2868, 460, 10.3, "island"),
    "iPhone18,3": _M("iPhone 17", 71.5, 149.6, 1206, 2622, 460, 10.3, "island"),
    "iPhone18,4": _M("iPhone Air", 74.7, 156.2, 1260, 2736, 460, 10.3, "island"),
}

DEFAULT = MODELS["iPhone14,5"]


def lookup(product_type: str) -> tuple[Model, bool]:
    """The model for a ProductType, and whether its dimensions are known."""
    model = MODELS.get(product_type)
    return (model, True) if model else (DEFAULT, False)


def from_pixels(name: str, w: int, h: int) -> Model:
    """Best guess for a phone missing from the table: modern panels are ~460 ppi with ~2.5 mm bezels."""
    w, h = min(w, h), max(w, h)
    sw, sh = w / 460 * 25.4, h / 460 * 25.4
    return Model(name, sw + 5.2, sh + 5.2, w, h, 460, 9.5, "island")
