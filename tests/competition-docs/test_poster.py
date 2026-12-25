"""育秀盃的海報和 2 張作品圖片。"""

import io
import re
from pathlib import Path

import pymupdf
import pytest
from helpers import (
    OUTPUT,
    PROGRAM,
    YUXIU,
    assert_draft,
    confirm,
    draw_picture,
    edit,
    outputs,
    run,
    write_confirmed,
)
from PIL import Image, ImageChops, ImageStat

A3 = (3508, 4961)
IMAGES = ("海報", "圖片1", "圖片2")
MOCK_RED = (179, 38, 30)


def open_output(project: Path, name: str) -> Image.Image:
    with Image.open(project / OUTPUT / f"{name}.jpg") as image:
        return image.convert("RGB")


def has_mock_mark(image: Image.Image) -> bool:
    """「示意圖」標記的紅底。測試的圖片和三組配色都沒有這個紅色。"""
    distance = ImageChops.difference(image, Image.new("RGB", image.size, MOCK_RED))
    near = distance.convert("L").point(lambda value: 255 if value < 6 else 0)
    return ImageStat.Stat(near).sum[0] / 255 > 10_000


def difference(one: Image.Image, other: Image.Image) -> float:
    size = (400, 400)
    pixels = ImageChops.difference(one.resize(size), other.resize(size))
    return max(ImageStat.Stat(pixels).mean)


def test_complete_work_becomes_a_poster_and_two_pictures(
    complete_project: Path,
) -> None:
    # 手機照片的檔案資訊裡常常有作者。
    exif = Image.Exif()
    exif[0x013B] = "Fictional Author"
    photo = complete_project / "比賽文件/圖片/作品圖一.png"
    with Image.open(photo) as image:
        image.save(photo, exif=exif)
    confirm(complete_project, "看過作品圖1")

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout + result.stderr
    assert outputs(complete_project) == {
        "YS24-0099_企劃書.pdf",
        "YS24-0099_作品名稱和說明.txt",
        "YS24-0099_海報.jpg",
        "YS24-0099_圖片1.jpg",
        "YS24-0099_圖片2.jpg",
    }
    sizes = {}
    for name in IMAGES:
        path = complete_project / OUTPUT / f"YS24-0099_{name}.jpg"
        assert path.stat().st_size < 5_000_000
        with Image.open(path) as image:
            assert image.format == "JPEG"
            assert image.info["dpi"] == (300, 300)
            assert not image.getexif()
            assert "comment" not in image.info
            sizes[name] = image.size
        assert b"Fictional Author" not in path.read_bytes()
    # 橫的圖片變成橫式，直的圖片變成直式。
    assert sizes == {"海報": A3, "圖片1": A3[::-1], "圖片2": A3}

    # 完整的例子裡，只有作品圖1 是示意圖。
    marked = [
        n
        for n in IMAGES
        if has_mock_mark(open_output(complete_project, f"YS24-0099_{n}"))
    ]
    assert marked == ["圖片1"]

    # 企劃書的作品圖就是另外上傳的這兩張。
    with pymupdf.open(complete_project / OUTPUT / "YS24-0099_企劃書.pdf") as pdf:
        xrefs = {image[0] for page in pdf for image in page.get_images()}
        embedded = [
            Image.open(io.BytesIO(pdf.extract_image(xref)["image"])).convert("RGB")
            for xref in xrefs
        ]
    for name in ("圖片1", "圖片2"):
        uploaded = open_output(complete_project, f"YS24-0099_{name}")
        assert min(difference(uploaded, image) for image in embedded) < 2


PURE = {"海報拍照": (255, 0, 255), "海報地圖": (0, 255, 0)}
LINE = (26, 73, 201)  # 晴空的框和號碼


def near(image: Image.Image, color: tuple[int, int, int], most: int) -> Image.Image:
    """和這個顏色很接近的地方是白色，其他是黑色。"""
    distance = ImageChops.difference(image, Image.new("RGB", image.size, color))
    bands = [
        band.point(lambda value: 255 if value < most else 0)
        for band in distance.split()
    ]
    return ImageChops.multiply(ImageChops.multiply(*bands[:2]), bands[2])


def put_marks(project: Path, places: tuple[str, ...], size: tuple[int, int]) -> None:
    """兩張海報畫面換成單色的圖，每張圖 2 個重點放在 places。"""
    for name, color in PURE.items():
        Image.new("RGB", size, color).save(project / f"比賽文件/圖片/{name}.png")
    poster = project / YUXIU / "海報.md"
    head, *parts = re.split(r"(?m)^(?=## )", poster.read_text("utf-8"))
    kept = [part for part in parts if "重點" not in part.splitlines()[0]]
    marks = [
        section(
            f"海報畫面{index // 2 + 1}重點{index % 2 + 1}",
            位置=place,
            中文="字" * 10,
            英文="library plan",
            預計="否",
        )
        for index, place in enumerate(places)
    ]
    poster.write_text(head + "".join([*kept, "\n", *marks]), "utf-8")


def cells(place: str) -> tuple[int, int, int, int]:
    """「C5 到 H8」的左、上、右、下，從 0 開始算格線。"""
    first, last = place.split(" 到 ") if "到" in place else (place, place)
    left, right = (ord(cell[0]) - ord("A") for cell in (first, last))
    return left, int(first[1:]) - 1, right + 1, int(last[1:])


def box_of(place: str, shot: tuple[int, int, int, int]) -> tuple[float, ...]:
    """這幾格在海報上的位置。shot 是整張截圖在海報上的位置。"""
    left, top, right, bottom = shot
    column, row = (right - left) / 26, (bottom - top) / 16
    a, b, c, d = cells(place)
    return (left + a * column, top + b * row, left + c * column, top + d * row)


def assert_shows_inside(
    same: Image.Image, box: tuple[float, ...], message: object, edge: int = 8
) -> None:
    """框裡的內容沒有被蓋住。相鄰的框共用一條線，會壓到邊上一點點，所以往內 8px。"""
    left, top, right, bottom = box
    inside = tuple(
        round(value) for value in (left + edge, top + edge, right - edge, bottom - edge)
    )
    if inside[2] > inside[0] and inside[3] > inside[1]:
        assert ImageStat.Stat(same.crop(inside)).mean[0] > 250, message


@pytest.mark.parametrize("size", [(1600, 900), (1600, 260), (900, 1600)])
@pytest.mark.parametrize(
    "places",
    [
        # 左右相鄰；上下疊在同一欄，線要往不同的方向走
        ("T5 到 V8", "W5 到 Z8", "C3 到 H5", "C9 到 H12"),
        # 圖的角落；很小的兩格
        ("A1 到 C2", "X15 到 Z16", "M8", "O8"),
        # 只有一欄寬的兩個框左右相鄰；上下相鄰
        ("J5 到 J8", "K5 到 K8", "D3 到 H8", "D9 到 H12"),
    ],
)
def test_frames_are_around_the_right_cells(
    complete_project: Path, places: tuple[str, ...], size: tuple[int, int]
) -> None:
    put_marks(complete_project, places, size)
    confirm(complete_project, "海報", "看過海報畫面1", "看過海報畫面2")

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    image = open_output(complete_project, "YS24-0099_海報")
    lines = near(image, LINE, 60)
    for index, color in enumerate(PURE.values()):
        same = near(image, color, 60)
        shot = same.getbbox()
        for place, other in (
            (places[index * 2], places[index * 2 + 1]),
            (places[index * 2 + 1], places[index * 2]),
        ):
            box = box_of(place, shot)
            assert_shows_inside(same, box, (place, other))
            # 框就在格子的外緣，四邊都有。
            # 上下兩邊的中間可能是號碼的外圈或連線，所以看靠近左邊的地方。
            near_left, middle_y = box[0] + 4, (box[1] + box[3]) / 2
            for x, y in (
                (box[0] - 5, middle_y),
                (box[2] + 5, middle_y),
                (near_left, box[1] - 5),
                (near_left, box[3] + 5),
            ):
                patch = (round(x - 6), round(y - 6), round(x + 6), round(y + 6))
                assert lines.crop(patch).getbbox(), (place, x, y)


@pytest.mark.parametrize("size", [(1600, 900), (900, 1600)])
@pytest.mark.parametrize(
    "places", [("W1 到 Z2", "A1 到 D3"), ("O1 到 Z9", "A12 到 Z16"), ("X1", "C12 到 H14")]
)
def test_mock_mark_does_not_cover_the_frames(
    complete_project: Path, places: tuple[str, ...], size: tuple[int, int]
) -> None:
    put_marks(complete_project, places * 2, size)
    for name in PURE:
        old = f"檔案：{name}.png\n示意圖："
        edit(complete_project, "圖片說明.md", f"{old}否", f"{old}是")
    confirm(complete_project, "圖片說明", "海報", "看過海報畫面1", "看過海報畫面2")

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    image = open_output(complete_project, "YS24-0099_海報")
    assert has_mock_mark(image)
    for color in PURE.values():
        same = near(image, color, 60)
        shot = same.getbbox()
        for place in places:
            assert_shows_inside(same, box_of(place, shot), place)


def test_mock_mark_stays_when_the_frames_fill_the_picture(
    complete_project: Path,
) -> None:
    put_marks(complete_project, ("A1 到 Z8", "A9 到 Z16") * 2, (1600, 900))
    for name in PURE:
        old = f"檔案：{name}.png\n示意圖："
        edit(complete_project, "圖片說明.md", f"{old}否", f"{old}是")
    confirm(complete_project, "圖片說明", "海報", "看過海報畫面1", "看過海報畫面2")

    assert run(complete_project, "make", "育秀盃").returncode == 0

    assert has_mock_mark(open_output(complete_project, "YS24-0099_海報"))


def test_frames_that_meet_at_a_corner_show_their_cells(complete_project: Path) -> None:
    places = ("C5 到 H8", "I9 到 M12")
    put_marks(complete_project, places * 2, (1600, 900))
    confirm(complete_project, "海報", "看過海報畫面1", "看過海報畫面2")

    assert run(complete_project, "make", "育秀盃").returncode == 0

    image = open_output(complete_project, "YS24-0099_海報")
    for color in PURE.values():
        same = near(image, color, 60)
        for place in places:
            box = box_of(place, same.getbbox())
            assert_shows_inside(same, box, place, edge=17)


def test_frames_show_on_a_picture_with_the_colour_of_the_line(
    complete_project: Path,
) -> None:
    places = ("C5 到 H8", "I5 到 M8", "C3 到 H8", "D9 到 G12")
    put_marks(complete_project, places, (1600, 900))
    confirm(complete_project, "海報", "看過海報畫面1", "看過海報畫面2")
    assert run(complete_project, "make", "育秀盃").returncode == 0
    image = open_output(complete_project, "YS24-0099_海報")
    shots = [near(image, color, 60).getbbox() for color in PURE.values()]

    # 大小一樣，所以截圖在海報上的位置不變。
    for blue, name in enumerate(PURE, LINE[2]):  # 兩張圖不能是同一張
        path = complete_project / f"比賽文件/圖片/{name}.png"
        Image.new("RGB", (1600, 900), (*LINE[:2], blue)).save(path)
    confirm(complete_project, "看過海報畫面1", "看過海報畫面2")
    assert run(complete_project, "make", "育秀盃").returncode == 0

    white = near(open_output(complete_project, "YS24-0099_海報"), (255, 255, 255), 90)
    for index, place in enumerate(places):
        left, top, right, bottom = box_of(place, shots[index // 2])
        x, y = left + 25, (top + bottom) / 2
        for side, patch in {
            "左": (left - 18, y - 4, left + 7, y + 4),
            "右": (right - 7, y - 4, right + 18, y + 4),
            "上": (x - 4, top - 18, x + 4, top + 7),
            "下": (x - 4, bottom - 7, x + 4, bottom + 18),
        }.items():
            assert white.crop([round(v) for v in patch]).getbbox(), (place, side)


def test_numbers_are_outside_the_picture(complete_project: Path) -> None:
    put_marks(
        complete_project,
        ("C3 到 H5", "S12 到 X14", "C12 到 H14", "J12 到 M14"),
        (1600, 900),
    )
    confirm(complete_project, "海報", "看過海報畫面1", "看過海報畫面2")

    assert run(complete_project, "make", "育秀盃").returncode == 0

    image = open_output(complete_project, "YS24-0099_海報")
    lines = near(image, LINE, 60)

    def has_number(x: float, y: float) -> bool:
        """號碼是實心的，中間的數字旁邊都是同一個顏色。"""
        patch = lines.crop((round(x - 40), round(y - 8), round(x - 24), round(y + 8)))
        return ImageStat.Stat(patch).mean[0] > 200

    first, second = (near(image, color, 60).getbbox() for color in PURE.values())
    column = [(box[2] - box[0]) / 26 for box in (first, second)]
    # 線比較短的那一邊：第 1 張一個在上面、一個在下面，第 2 張兩個都在下面。
    assert has_number(first[0] + 5 * column[0], first[1] - 61)
    assert has_number(first[0] + 21 * column[0], first[3] + 61)
    assert has_number(second[0] + 5 * column[1], second[3] + 61)
    assert has_number(second[0] + 11 * column[1], second[3] + 61)


@pytest.mark.parametrize(
    "place", ["Ｃ５到Ｈ８", "c5 ～ h8", "C5-H8", "H8 到 C5", "C 5 到 H 8"]
)
def test_other_ways_to_write_the_same_cells(complete_project: Path, place: str) -> None:
    def poster() -> bytes:
        assert run(complete_project, "make", "育秀盃").returncode == 0
        return (complete_project / OUTPUT / "YS24-0099_海報.jpg").read_bytes()

    first = poster()
    edit(complete_project, "海報.md", "位置：C5 到 H8", f"位置：{place}")
    confirm(complete_project, "海報")

    assert poster() == first


GRIDS = f"{YUXIU}/格子圖"


def test_grid_draws_both_pictures_before_the_student_confirms(
    complete_project: Path,
) -> None:
    put_marks(complete_project, ("C5 到 H8", "", "", ""), (800, 450))

    result = run(complete_project, "grid", "育秀盃")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "格子圖" in result.stdout and "海報畫面1.png" in result.stdout
    assert "C5 到 H8" in result.stdout
    for title, color in zip(("海報畫面1", "海報畫面2"), PURE.values(), strict=True):
        with Image.open(complete_project / GRIDS / f"{title}.png") as opened:
            image = opened.convert("RGB")
        left, top, right, bottom = near(image, color, 60).getbbox()
        # 標籤在圖的外面，四邊都有。
        assert min(left, top, image.width - right, image.height - bottom) > 20
        # 每一格至少 24px，看得清楚。
        assert (right - left) / 26 >= 24 and (bottom - top) / 16 >= 24
        red = near(image, (208, 32, 32), 40).getbbox()
        if title == "海報畫面2":
            assert red is None
            continue
        # 現在的位置用紅框畫出來。
        column, row = (right - left) / 26, (bottom - top) / 16
        expected = (left + 2 * column, top + 4 * row, left + 8 * column, top + 8 * row)
        assert max(abs(a - b) for a, b in zip(red, expected, strict=True)) < row


def test_grid_keeps_the_shape_of_a_large_picture(complete_project: Path) -> None:
    put_marks(complete_project, ("", "", "", ""), (6000, 2000))

    assert run(complete_project, "grid", "育秀盃").returncode == 0

    with Image.open(complete_project / GRIDS / "海報畫面1.png") as opened:
        image = opened.convert("RGB")
    left, top, right, bottom = near(image, PURE["海報拍照"], 60).getbbox()
    assert abs((right - left) / (bottom - top) - 3) < 0.05


def test_grid_waits_for_the_second_picture(complete_project: Path) -> None:
    edit(complete_project, "圖片說明.md", "檔案：海報地圖.png", "檔案：")

    result = run(complete_project, "grid", "育秀盃")

    assert result.returncode == 0, result.stdout
    assert "海報畫面2：還沒填「檔案」" in result.stdout
    assert [p.name for p in (complete_project / GRIDS).iterdir()] == ["海報畫面1.png"]


def test_grid_says_which_picture_is_missing(complete_project: Path) -> None:
    assert run(complete_project, "grid", "育秀盃").returncode == 0
    (complete_project / "比賽文件/圖片/海報拍照.png").unlink()

    result = run(complete_project, "grid", "育秀盃")

    assert result.returncode == 1
    assert "海報畫面1：找不到圖片「海報拍照.png」" in result.stdout
    # 舊的格子圖不是現在的圖片，所以不留著。
    assert [p.name for p in (complete_project / GRIDS).iterdir()] == ["海報畫面2.png"]


Fields = dict[str, str]
FIRST, SECOND = "主流程", "第二種流程"


def section(title: str, **fields: str) -> str:
    lines = [f"{name}：{value}" for name, value in fields.items()]
    return "\n".join([f"## {title}", *lines, "", ""])


def poster_text(
    *,
    longest: bool,
    users: int,
    parts: int,
    links: list[tuple[int, int, str]],
    steps: int,
    decisions: list[tuple[int, str]],
    marks: int,
    rows: tuple[int, int],
    result: Fields,
    planned: str = "否",
) -> str:
    """虛構的海報內容。每一段都是規則允許的最長或最短。

    方塊的號碼：先是使用者，再是主體，再是部分。decisions 是（接在第幾步，再接到哪裡）。
    """

    def zh(maximum: int, minimum: int = 1) -> str:
        return "字" * (maximum if longest else minimum)

    def en(maximum: int, minimum: int = 1) -> str:
        words = ("library " * 14)[: maximum if longest else minimum]
        return words[:-1] + "y" if words.endswith(" ") else words

    names = [letter + zh(7, 0) for letter in "甲乙丙丁戊己"[: users + 1 + parts]]
    icons = ("AI", "資料庫", "聊天", "感測器")
    text = ""
    for title, zh_limits, en_limits in (
        ("一句話介紹", (26, 8), (75, 10)),
        ("問題", (40, 12), (110, 20)),
        ("做法", (40, 12), (110, 20)),
    ):
        text += section(title, 中文=zh(*zh_limits), 英文=en(*en_limits))
    for number, name in enumerate(names):
        fields = {"中文": name, "英文": en(20), "做什麼": zh(10)}
        if number < users:
            text += section(f"使用者{number + 1}", **fields)
        elif number == users:
            fields["做什麼"] = zh(20)
            text += section("主體", 圖示="網頁", **fields, 預計=planned)
        else:
            index = number - users
            icon = icons[index - 1]
            text += section(f"部分{index}", 圖示=icon, **fields, 預計=planned)
    if any(flow == SECOND for _, _, flow in links):
        text += section("兩種流程", 主流程=zh(6), 第二種流程=zh(6))
    for number, (start, end, flow) in enumerate(links, 1):
        text += section(
            f"連線{number}",
            從=names[start],
            到=names[end],
            中文=zh(8),
            英文=en(20),
            流程=flow,
            預計=planned,
        )
    for number in range(1, steps + 1):
        text += section(f"步驟{number}", 中文=zh(10), 英文=en(20), 預計=planned)
    for number, (after, target) in enumerate(decisions, 1):
        text += section(
            f"判斷{number}",
            接在=f"步驟{after}",
            中文=zh(8),
            英文=en(14),
            可以=zh(3),
            可以英文=en(6),
            不行=zh(3),
            不行英文=en(6),
            不行時做=zh(8),
            不行時做英文=en(20),
            再接到=target,
            預計=planned,
        )
    for picture in (1, 2):
        for number, place in enumerate(("C5 到 H8", "P11 到 W14")[:marks], 1):
            text += section(
                f"海報畫面{picture}重點{number}",
                位置=place,
                中文=zh(10),
                英文=en(24),
                預計=planned,
            )
    for number in range(1, rows[0] + 1):
        text += section(f"技術{number}", 用途=zh(6), 工具=zh(8), 英文=en(14))
    text += section("測試結果", **result)
    for number in range(1, rows[1] + 1):
        text += section(f"接下來{number}", 時間=zh(6), 事=zh(10), 英文=en(16))
    return text


LONG_RESULT = {
    "狀態": "有試用",
    "數字": "100/120",
    "中文": "字" * 16,
    "英文": "library " * 4 + "libraryy",
    "沒成功": "字" * 15,
}
SMALLEST = {
    "longest": False,
    "users": 1,
    "parts": 1,
    "links": [(0, 1, ""), (1, 2, "")],
    "steps": 3,
    "decisions": [],
    "marks": 1,
    "rows": (2, 1),
    "result": {"狀態": "尚未測試"},
}
ONE_USER_FOUR_PARTS = {
    "longest": True,
    "users": 1,
    "parts": 4,
    "links": [
        *((0, 1, ""), (1, 0, ""), (1, 2, ""), (2, 1, "")),
        *((1, 3, ""), (3, 1, ""), (1, 4, ""), (1, 5, "")),
    ],
    "steps": 8,
    # 一條往後跳到另一行，一條回到前面，圖裡用步驟的號碼表示。
    "decisions": [(3, "步驟5"), (6, "步驟1")],
    "marks": 2,
    "rows": (4, 3),
    "result": LONG_RESULT,
    "planned": "是",
}
TWO_FLOWS = ONE_USER_FOUR_PARTS | {
    "users": 2,
    "parts": 3,
    "links": [
        *((0, 2, FIRST), (2, 0, FIRST), (1, 2, SECOND), (2, 3, FIRST)),
        *((3, 2, FIRST), (2, 4, FIRST), (4, 2, FIRST), (2, 5, FIRST), (5, 2, FIRST)),
    ],
    "decisions": [(1, "步驟3"), (7, "結束")],
    "planned": "否",
}
ONE_DECISION = SMALLEST | {
    "longest": True,
    "steps": 5,
    "decisions": [(2, "步驟1")],
    "result": {"狀態": "尚未測試", "中文": "字" * 16, "英文": "library plan"},
}


@pytest.mark.parametrize(
    ("content", "screenshot"),
    [
        (SMALLEST, (1600, 900)),
        (SMALLEST, (900, 1600)),
        (ONE_DECISION, (1600, 300)),
        (ONE_USER_FOUR_PARTS, (1600, 900)),
        (ONE_USER_FOUR_PARTS, (900, 1600)),
        (TWO_FLOWS, (1600, 900)),
    ],
)
def test_every_allowed_poster_fits(
    complete_project: Path, content: dict, screenshot: tuple[int, int]
) -> None:
    """最少和最多的方塊、最短和最長的文字，海報和企劃書都放得下。"""
    (complete_project / YUXIU / "海報.md").write_text(poster_text(**content), "utf-8")
    draw_picture(complete_project / "比賽文件/圖片/海報拍照.png", screenshot, "#e2a15b")
    confirm(complete_project, "海報", "看過海報畫面1")

    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    ("places", "size", "mock", "edge"),
    [
        # 格子很小時，框線也變細，中間隔一格的框不會蓋住對方
        (("M8", "O8"), (900, 1600), "否", 3),
        # 下面的空位剛好放得下「示意圖」
        (("F5 到 I12", "O4 到 Z12"), (1600, 900), "是", 2),
        # 只有一欄寬的框旁邊有比較高的框，連線不會蓋住它
        (("S12", "T7 到 T15"), (900, 1600), "否", 3),
        # 連線的中心剛好在另一個框的邊上
        (("A8 到 R9", "I10 到 I11"), (1200, 1600), "是", 4),
    ],
)
def test_small_screenshots_on_the_fullest_poster_show_the_framed_cells(
    complete_project: Path,
    places: tuple[str, str],
    size: tuple[int, int],
    mock: str,
    edge: int,
) -> None:
    (complete_project / YUXIU / "海報.md").write_text(poster_text(**TWO_FLOWS), "utf-8")
    put_marks(complete_project, places * 2, size)
    for name in PURE:
        old = f"檔案：{name}.png\n示意圖："
        edit(complete_project, "圖片說明.md", f"{old}否", f"{old}{mock}")
    confirm(complete_project, "圖片說明", "海報", "看過海報畫面1", "看過海報畫面2")

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    image = open_output(complete_project, "YS24-0099_海報")
    assert has_mock_mark(image) == (mock == "是")
    for color in PURE.values():
        same = near(image, color, 90)
        shot = same.getbbox()
        for place in places:
            box = box_of(place, shot)
            assert box[2] - box[0] > 2 * edge + 1, "格子太小，測不到"
            assert_shows_inside(same, box, place, edge)


@pytest.mark.parametrize(
    ("places", "size", "near_x"),
    [
        (("C5 到 J12", "T13 到 U13"), (1200, 1600), 3),
        # 兩個號碼靠很近，連線是斜的，所以看寬一點
        (("E4 到 J7", "K5 到 S12"), (1200, 1600), 30),
        (("B3 到 R13", "S12"), (1600, 900), 3),
        # 標籤只有一個地方可以放，連線一定會經過那裡
        (("K1 到 Z11", "K12"), (1200, 1600), 3),
    ],
)
def test_mock_mark_does_not_hide_the_line_to_a_number(
    complete_project: Path,
    places: tuple[str, str],
    size: tuple[int, int],
    near_x: int,
) -> None:
    (complete_project / YUXIU / "海報.md").write_text(poster_text(**TWO_FLOWS), "utf-8")
    put_marks(complete_project, places * 2, size)
    for name in PURE:
        old = f"檔案：{name}.png\n示意圖："
        edit(complete_project, "圖片說明.md", f"{old}否", f"{old}是")
    confirm(complete_project, "圖片說明", "海報", "看過海報畫面1", "看過海報畫面2")

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    image = open_output(complete_project, "YS24-0099_海報")
    assert has_mock_mark(image)
    lines = near(image, LINE, 90)

    def shown(x: float, top: float, bottom: float) -> float:
        """從框到圖的邊，有幾成的高度看得到連線。"""
        if bottom - top < 2:
            return 1  # 框貼著圖的邊，號碼直接碰到框
        left, right = round(x - near_x), round(x + near_x)
        rows = [
            lines.crop((left, y, right, y + 1)).getbbox()
            for y in range(round(top), round(bottom))
        ]
        return sum(row is not None for row in rows) / len(rows)

    for color in PURE.values():
        shot = near(image, color, 90).getbbox()
        for place in places:
            left, top, right, bottom = box_of(place, shot)
            x = (left + right) / 2
            above, below = shown(x, shot[1], top - 15), shown(x, bottom + 15, shot[3])
            assert max(above, below) > 0.9, (place, above, below)


def test_example_in_the_format_guide_is_complete(complete_project: Path) -> None:
    """說明裡可以照抄的例子，真的能通過檢查。"""
    guide = PROGRAM.parents[1] / "references/folder-format.md"
    example = guide.read_text("utf-8").split("### 完整的例子")[1].split("```")[1]
    (complete_project / YUXIU / "海報.md").write_text(example, "utf-8")
    confirm(complete_project, "海報")

    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 0, result.stdout


def test_colours_and_text_change_the_poster_but_the_team_name_does_not(
    complete_project: Path,
) -> None:
    def make() -> dict[str, bytes]:
        assert run(complete_project, "make", "育秀盃").returncode == 0
        return {
            name: (complete_project / OUTPUT / f"YS24-0099_{name}.jpg").read_bytes()
            for name in IMAGES
        }

    first = make()
    edit(complete_project, "基本資料.md", "雲朵實驗隊", "另外一個隊伍")
    assert make() == first

    corners = {"晴空": first["海報"]}
    for old, new in (("晴空", "森林"), ("森林", "暖陽")):
        edit(complete_project, "基本資料.md", f"配色：{old}", f"配色：{new}")
        corners[new] = make()["海報"]
    colors = {
        Image.open(io.BytesIO(content)).getpixel((20, 20))
        for content in corners.values()
    }
    assert len(colors) == 3

    edit(complete_project, "海報.md", "right shelf", "correct shelf")
    confirm(complete_project, "海報")
    assert make()["海報"] != corners["暖陽"]


@pytest.mark.parametrize("mocks", [("海報拍照",), ("海報拍照", "海報地圖")])
def test_mock_pictures_are_marked_on_the_poster(
    complete_project: Path, mocks: tuple[str, ...]
) -> None:
    for name in mocks:
        edit(
            complete_project,
            "圖片說明.md",
            f"檔案：{name}.png\n示意圖：否",
            f"檔案：{name}.png\n示意圖：是",
        )
    confirm(complete_project, "圖片說明")

    assert run(complete_project, "make", "育秀盃").returncode == 0
    assert has_mock_mark(open_output(complete_project, "YS24-0099_海報"))


def test_text_rules(complete_project: Path) -> None:
    edit(complete_project, "基本資料.md", "配色：晴空", "配色：彩虹")
    for old, new in (
        ("中文：拍一下書背，就知道書要放回哪裡", "中文：找書"),
        ("英文：Snap a book spine and see where it belongs", "英文："),
        ("中文：用手機拍下書背", "中文：" + "字" * 11),
        ("英文：Take a photo", "英文：Take a 照片"),
        ("中文：AI 讀出索書號", "中文：Read title"),
        ("中文：看書架位置", "中文：1. 看位置"),
        ("中文：跟著地圖走", "中文：跟著 *地圖* 走"),
        ("英文：See the shelf", "英文：See the shelf on the map"),
        ("## 接下來2", "## 亮點3"),
    ):
        edit(complete_project, "海報.md", old, new)
    confirmed = run(complete_project, "check", "育秀盃", "--confirm", "海報")
    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 1
    assert "配色不能是「彩虹」" in result.stdout
    for message in (
        "一句話介紹（中文）：現在 2 字，要 8～26 字",
        "一句話介紹（英文）：還沒有內容",
        "步驟1（中文）：現在 11 字，最多 10 字",
        "步驟1（英文）：英文裡有中文",
        "步驟2（中文）：這一段要用中文寫",
        "步驟3（中文）只能寫一行，也不能加編號或記號",
        "步驟3（英文）：現在 24 個字母，最多 20 個字母",
        "步驟4（中文）：不能用斜體",
        "不認得標題「亮點3」",
    ):
        assert message in result.stdout
        # 記錄確認時就先提醒，不用等到檢查。
        assert message in confirmed.stdout


NEW_LINK = "\n## 連線7\n從：{}\n到：{}\n中文：資料\n英文：Data\n預計：否\n\n## 步驟1"
NEW_DECISION = (
    "## 判斷2\n接在：{}\n中文：對嗎？\n英文：Right?\n可以：對\n可以英文：Yes\n"
    "不行：不對\n不行英文：No\n再接到：{}\n預計：否\n\n## 海報畫面1重點1"
)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        # 每一段
        ("圖示：AI", "圖示：機器人", "部分1：圖示不能是「機器人」"),
        ("圖示：AI", "圖示：", "部分1：還沒填「圖示」"),
        ("## 步驟3", "## 步驟5", "步驟3是空的，但是步驟5有內容"),
        ("位置：C5 到 H8", "位置：旁邊", "海報畫面1重點1：位置不能是「旁邊」"),
        ("位置：C5 到 H8", "位置：左上", "「左上」這種寫法不用了"),
        ("位置：C5 到 H8", "位置：C5 到 H17", "位置不能是「C5 到 H17」"),
        ("位置：C5 到 H8", "位置：C0", "位置不能是「C0」"),
        ("位置：C5 到 H8", "位置：", "海報畫面1重點1：還沒填「位置」"),
        ("做什麼：讀出書背的文字", "顏色：紅色", "不能設定「顏色」"),
        ("做什麼：讀出書背的文字", "字體大小：80", "不能設定「字體大小」"),
        # 架構圖
        ("## 主體", "## 部分3", "主體：還沒填「圖示」"),
        ("中文：館藏清單", "中文：語言模型", "部分1和部分2的中文名稱一樣"),
        ("到：館藏清單", "到：書單", "連線4：「到」找不到叫「書單」的部分"),
        ("到：館藏清單", "到：手機網頁", "連線4：起點和終點都是「手機網頁」"),
        (
            "\n## 步驟1",
            NEW_LINK.format("小義工", "館藏清單"),
            "連線7：畫不出「小義工」直接連到「館藏清單」的線",
        ),
        (
            "\n## 步驟1",
            (
                "\n## 部分3\n圖示：聊天\n中文：聊天群組\n英文：Chat\n做什麼：通知大家\n"
                "預計：是\n\n## 步驟1"
            ),
            "部分3「聊天群組」沒有連線",
        ),
        (
            "中文：地圖\n英文：Map\n流程：",
            "中文：地圖\n英文：Map\n流程：第二種流程",
            "有連線是「第二種流程」，但是還沒寫「兩種流程」",
        ),
        (
            "\n## 步驟1",
            "\n## 兩種流程\n主流程：放書\n第二種流程：借書\n\n## 步驟1",
            "寫了「兩種流程」，但是沒有連線是「第二種流程」",
        ),
        # 流程圖
        ("接在：步驟2", "接在：步驟9", "判斷1：「接在」找不到「步驟9」"),
        ("接在：步驟2", "接在：步驟4", "判斷1：接在最後一步步驟4的後面"),
        ("再接到：步驟1", "再接到：重來", "判斷1：「再接到」找不到「重來」"),
        ("不行時做英文：Ask to retake", "不行時做英文：", "只填了一個"),
        (
            "## 海報畫面1重點1",
            NEW_DECISION.format("步驟2", "步驟1"),
            "判斷2：步驟2後面已經有一個判斷",
        ),
        (
            "## 海報畫面1重點1",
            NEW_DECISION.format("步驟1", "步驟3"),
            "判斷2：「不對」那條路直接接到後面的步驟3",
        ),
        # 實際畫面和測試結果
        (
            "## 海報畫面2重點1",
            (
                "## 海報畫面1重點2\n位置：H8 到 K9\n中文：書名\n英文：Title\n預計：否\n\n"
                "## 海報畫面2重點1"
            ),
            "海報畫面1的兩個框「C5 到 H8」和「H8 到 K9」疊在一起",
        ),
        ("數字：46/50", "數字：很多", "測試結果：數字不能是「很多」"),
        ("狀態：有試用", "狀態：", "測試結果：還沒填「狀態」"),
        ("狀態：有試用", "狀態：尚未測試", "不能有「數字」"),
    ],
)
def test_poster_rules(complete_project: Path, old: str, new: str, message: str) -> None:
    edit(complete_project, "海報.md", old, new)

    confirmed = run(complete_project, "check", "育秀盃", "--confirm", "海報")
    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 1
    assert message in confirmed.stdout
    assert message in result.stdout


def test_full_width_slash_in_the_score_looks_the_same(complete_project: Path) -> None:
    def poster() -> bytes:
        assert run(complete_project, "make", "育秀盃").returncode == 0
        return (complete_project / OUTPUT / "YS24-0099_海報.jpg").read_bytes()

    first = poster()
    edit(complete_project, "海報.md", "數字：46/50", "數字：４６／５０")
    confirm(complete_project, "海報")

    assert poster() == first


def test_blank_link_is_not_drawn_to_a_part_without_a_name(
    complete_project: Path,
) -> None:
    edit(complete_project, "海報.md", "中文：館藏清單", "中文：")
    edit(complete_project, "海報.md", "到：館藏清單", "到：")
    edit(complete_project, "海報.md", "從：館藏清單", "從：")

    result = run(complete_project, "check", "育秀盃", "--confirm", "海報")

    assert "部分2「」沒有連線" in result.stdout


def test_unknown_icon_lists_the_names(complete_project: Path) -> None:
    edit(complete_project, "海報.md", "圖示：AI", "圖示：LINE")

    result = run(complete_project, "check", "育秀盃", "--confirm", "海報")

    for name in ("人", "網頁", "資料庫", "聊天", "通用"):
        assert f"「{name}」" in result.stdout
    assert "沒有合適的就用「通用」" in result.stdout


def test_too_many_and_too_few_blocks(complete_project: Path) -> None:
    few = SMALLEST | {"parts": 0, "links": [(0, 1, ""), (1, 0, "")]}
    many = ONE_USER_FOUR_PARTS | {
        "links": [(1, part, "") for part in (0, 2, 2, 3, 3, 4, 4, 5, 5)]
    }
    path = complete_project / YUXIU / "海報.md"
    for content, message in (
        (few, "架構圖現在有 2 個方塊，要 3～6 個"),
        (many, "架構圖的右邊放不下"),
    ):
        path.write_text(poster_text(**content), "utf-8")
        result = run(complete_project, "check", "育秀盃", "--confirm", "海報")
        assert message in result.stdout


def test_title_that_is_too_long_for_the_poster(complete_project: Path) -> None:
    write_confirmed(complete_project, "作品名稱_中文", "很長的名稱" * 12)

    assert_draft(complete_project, "[海報] 作品名稱放不下", "縮短「文字/作品名稱")


def test_missing_picture_and_changed_poster_text_make_a_draft(
    complete_project: Path,
) -> None:
    (complete_project / "比賽文件/圖片/作品圖二.png").unlink()
    edit(complete_project, "海報.md", "用手機拍下書背", "用平板拍下書背")

    assert_draft(
        complete_project,
        "作品圖2：找不到圖片「作品圖二.png」",
        "[海報.md] 確認以後又改過",
        "--confirm 海報",
    )
    assert outputs(complete_project) == {
        "草稿_YS24-0099_企劃書.pdf",
        "草稿_YS24-0099_作品名稱和說明.txt",
        "草稿_YS24-0099_海報.jpg",
        "草稿_YS24-0099_圖片1.jpg",
    }


@pytest.mark.parametrize(
    ("mode", "scale", "kind", "clear"),
    [
        ("I;16", 256, "PNG", None),
        # 透明的那一個灰色變白，其他的灰色不變。
        ("I;16", 256, "PNG", 200 * 256),
        ("L", 1, "PNG", None),
        ("I", 1, "TIFF", None),
    ],
)
def test_a_grey_picture_keeps_its_grey(
    complete_project: Path, mode: str, scale: int, kind: str, clear: int | None
) -> None:
    greys = (0, 100, 200)
    image = Image.new(mode, (1600, 1131))
    for column, grey in enumerate(greys):
        # Pillow 用數字填 16 位元的圖片時，會填成 0，所以貼一張圖。
        image.paste(Image.new(mode, (534, 1131), grey * scale), (column * 533, 0))
    options = {} if clear is None else {"transparency": clear}
    path = complete_project / "比賽文件/圖片/作品圖一.png"
    image.save(path, kind, **options)
    confirm(complete_project, "看過作品圖1")

    assert run(complete_project, "make", "育秀盃").returncode == 0

    made = open_output(complete_project, "YS24-0099_圖片1")
    for column, grey in enumerate(greys):
        expected = 255 if clear == grey * scale else grey
        colour = made.getpixel((made.width * (2 * column + 1) // 6, made.height // 2))
        assert max(abs(value - expected) for value in colour) < 4


def test_large_pictures_are_compressed_until_they_cannot(
    complete_project: Path,
) -> None:
    pictures = complete_project / "比賽文件/圖片"
    Image.effect_noise(A3, 25).save(pictures / "作品圖一.png")
    Image.effect_noise(A3, 120).save(pictures / "作品圖二.png")

    assert_draft(complete_project, "[圖片2] 檔案有", "已經壓到最低品質")

    result = run(complete_project, "check", "育秀盃")
    assert "[圖片1]" not in result.stdout
    fitted = complete_project / OUTPUT / "草稿_YS24-0099_圖片1.jpg"
    assert 1_000_000 < fitted.stat().st_size < 5_000_000
