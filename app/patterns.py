from typing import List, Tuple

GRID: List[Tuple[float, float]] = [
    (0.0, 0.0), (0.5, 0.0), (1.0, 0.0),
    (0.0, 0.5), (0.5, 0.5), (1.0, 0.5),
    (0.0, 1.0), (0.5, 1.0), (1.0, 1.0),
]

COMMON_PATTERNS: List[str] = [
    "1478", "12369874", "123456789", "987654321", "123654789",
    "14789632", "789456123", "369852147", "147258369", "741258369",
    "12345678", "87654321", "159357456", "753159258", "159753456",
    "14789", "1236", "1235", "1456", "1258", "1456789", "3698741",
    "159753", "1234567890", "741852963", "159456789", "258369147",
    "123456789", "147852369", "963258147", "147852", "753852963",
    "1597534568", "7894561235", "1472583695", "3698521478",
    "123654", "456789", "147896", "321654987", "741852",
    "123547869", "1593574568", "789654321", "13579", "2468",
    "147896325", "159258357", "7531592584", "963852741",
]

PATTERN_SET: List[str] = []
_seen = set()
for p in COMMON_PATTERNS:
    if p not in _seen:
        _seen.add(p)
        PATTERN_SET.append(p)


def pattern_to_points(pattern: str, screen_w: int, screen_h: int) -> List[Tuple[int, int]]:
    pts = []
    size = min(screen_w, screen_h)
    box = int(size * 0.62)
    cx = screen_w // 2
    cy = int(screen_h * 0.47)
    left = cx - box // 2
    top = cy - box // 2
    for ch in pattern:
        if ch < "0" or ch > "8":
            continue
        gx, gy = GRID[int(ch)]
        x = int(left + gx * box)
        y = int(top + gy * box)
        pts.append((x, y))
    return pts
