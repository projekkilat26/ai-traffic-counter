CATEGORIES = [
    "Mobil",
    "Pickup",
    "Bus",
    "Truk",
    "Motor",
    "Sepeda",
    "Pejalan Kaki",
    "Lain-lainnya",
]

CATEGORY_COLORS = {
    "Mobil": (59, 130, 246),
    "Pickup": (16, 185, 129),
    "Bus": (245, 158, 11),
    "Truk": (239, 68, 68),
    "Motor": (168, 85, 247),
    "Sepeda": (6, 182, 212),
    "Pejalan Kaki": (236, 72, 153),
    "Lain-lainnya": (156, 163, 175),
}

COCO_TO_CATEGORY = {
    "car": "Mobil",
    "pickup": "Pickup",
    "bus": "Bus",
    "truck": "Truk",
    "motorcycle": "Motor",
    "motorbike": "Motor",
    "bicycle": "Sepeda",
    "person": "Pejalan Kaki",
    "pedestrian": "Pejalan Kaki",
    "train": "Lain-lainnya",
    "boat": "Lain-lainnya",
}

DIRECTION_OPTIONS = [
    ("all", "Semua Arah (<->)"),
    ("up", "Ke Atas / Masuk (Naik)"),
    ("down", "Ke Bawah / Keluar (Turun)"),
    ("right", "Ke Kanan (->)"),
    ("left", "Ke Kiri (<-)"),
]


def map_class_to_category(class_name: str, bbox_w: float = 0, bbox_h: float = 0, use_pickup_heuristic: bool = False) -> str:
    name = class_name.strip().lower()
    if name in COCO_TO_CATEGORY:
        cat = COCO_TO_CATEGORY[name]
        if use_pickup_heuristic and name == "truck" and bbox_h > 0:
            aspect = bbox_w / bbox_h
            if 1.1 <= aspect <= 1.9 and bbox_w * bbox_h < 45000:
                return "Pickup"
        return cat
    return "Lain-lainnya"
