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


@pytest.mark.parametrize("size", [(1600, 900), (1600, 260), (900, 1600)])
@pytest.mark.parametrize(
    "places",
    [
        ("左", "右", "左上", "中"),
        ("上", "下", "中", "左下"),
        ("右上", "右", "右下", "中"),
    ],
)
def test_numbers_do_not_cover_the_screenshots(
    complete_project: Path, places: tuple[str, ...], size: tuple[int, int]
) -> None:
    # 整張圖都是同一個顏色，所以蓋在圖上的東西都看得出來。
    colors = {"海報拍照": (255, 0, 255), "海報地圖": (0, 255, 0)}
    for name, color in colors.items():
        path = complete_project / f"比賽文件/圖片/{name}.png"
        Image.new("RGB", size, color).save(path)
    poster = complete_project / YUXIU / "海報.md"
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
    confirm(complete_project, "海報", "看過海報畫面1", "看過海報畫面2")

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    image = open_output(complete_project, "YS24-0099_海報")
    for color in colors.values():
        distance = ImageChops.difference(image, Image.new("RGB", A3, color))
        channels = [
            band.point(lambda value: 255 if value < 60 else 0)
            for band in distance.split()
        ]
        same = ImageChops.multiply(ImageChops.multiply(*channels[:2]), channels[2])
        left, top, right, bottom = same.getbbox()
        # 只看框內 24px 以內，不看圖的圓角。
        inside = same.crop((left + 24, top + 24, right - 24, bottom - 24))
        assert ImageStat.Stat(inside).mean[0] > 254.9
        # 圓角以外的邊也沒有被蓋住。
        for edge in (
            (left + 30, top + 4, right - 30, top + 12),
            (left + 30, bottom - 12, right - 30, bottom - 4),
            (left + 4, top + 30, left + 12, bottom - 30),
            (right - 12, top + 30, right - 4, bottom - 30),
        ):
            assert ImageStat.Stat(same.crop(edge)).mean[0] > 254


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
        for number, place in enumerate(("左上", "右下")[:marks], 1):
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
        ("位置：左上", "位置：旁邊", "海報畫面1重點1：位置不能是「旁邊」"),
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
                "## 海報畫面1重點2\n位置：左上\n中文：書名\n英文：Title\n預計：否\n\n"
                "## 海報畫面2重點1"
            ),
            "海報畫面1的兩個重點都在「左上」",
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
