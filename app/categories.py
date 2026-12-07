import math

CATEGORIES = [
    "Mobil",
    "Pickup",
    "Truk",
    "Bus",
    "Motor",
    "Sepeda",
    "Orang",
]

CATEGORY_COLORS = {
    "Mobil": (59, 130, 246),
    "Pickup": (16, 185, 129),
    "Truk": (239, 68, 68),
    "Bus": (245, 158, 11),
    "Motor": (168, 85, 247),
    "Sepeda": (6, 182, 212),
    "Orang": (236, 72, 153),
}

COCO_TO_CATEGORY = {
    "car": "Mobil",
    "pickup": "Pickup",
    "truck": "Truk",
    "bus": "Bus",
    "motorcycle": "Motor",
    "motorbike": "Motor",
    "bicycle": "Sepeda",
    "person": "Orang",
    "pedestrian": "Orang",
}

DIRECTION_OPTIONS = [
    ("all", "Semua Arah (<->)"),
    ("up", "Ke Atas (↑)"),
    ("up_right", "Diagonal Kanan Atas (↗)"),
    ("right", "Ke Kanan (→)"),
    ("down_right", "Diagonal Kanan Bawah (↘)"),
    ("down", "Ke Bawah (↓)"),
    ("down_left", "Diagonal Kiri Bawah (↙)"),
    ("left", "Ke Kiri (←)"),
    ("up_left", "Diagonal Kiri Atas (↖)"),
]

_SQRT2_INV = 1.0 / math.sqrt(2.0)
DIRECTION_VECTORS = {
    "up": (0.0, -1.0),
    "up_right": (_SQRT2_INV, -_SQRT2_INV),
    "right": (1.0, 0.0),
    "down_right": (_SQRT2_INV, _SQRT2_INV),
    "down": (0.0, 1.0),
    "down_left": (-_SQRT2_INV, _SQRT2_INV),
    "left": (-1.0, 0.0),
    "up_left": (-_SQRT2_INV, -_SQRT2_INV),
}


def map_class_to_category(
    class_name: str, bbox_w: float = 0, bbox_h: float = 0, use_pickup_heuristic: bool = False
) -> str | None:
    name = class_name.strip().lower()
    if name in COCO_TO_CATEGORY:
        cat = COCO_TO_CATEGORY[name]
        if use_pickup_heuristic and name == "truck" and bbox_h > 0:
            aspect = bbox_w / bbox_h
            if 1.1 <= aspect <= 1.9 and bbox_w * bbox_h < 45000:
                return "Pickup"
        return cat
    return None
