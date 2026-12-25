"""育秀盃的海報和 2 張作品圖片。"""

import io
from pathlib import Path

import pymupdf
import pytest
from helpers import (
    OUTPUT,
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


# 每一段的字數：中文最少、最多，英文最少、最多。
LIMITS = {
    "一句話介紹": (10, 24, 4, 16),
    "問題": (25, 50, 12, 30),
    "步驟1": (4, 16, 2, 10),
    "步驟2": (4, 16, 2, 10),
    "步驟3": (4, 16, 2, 10),
    "亮點1": (6, 24, 3, 12),
    "亮點2": (6, 24, 3, 12),
    "亮點3": (6, 24, 3, 12),
}


def write_poster(project: Path, longest: bool) -> None:
    # 英文平均一個單字大約 5 個字母，這裡用 7 個字母。
    lines = []
    for part, (low, high, few, many) in LIMITS.items():
        lines += [
            f"## {part}",
            f"中文：{'字' * (high if longest else low)}",
            f"英文：{' '.join(['library'] * (many if longest else few))}",
        ]
    (project / YUXIU / "海報.md").write_text("\n".join(lines), "utf-8")


@pytest.mark.parametrize("longest", [True, False])
@pytest.mark.parametrize("screenshot", [(1600, 900), (900, 1600)])
def test_every_allowed_length_fits(
    complete_project: Path, screenshot: tuple[int, int], longest: bool
) -> None:
    write_poster(complete_project, longest)
    draw_picture(complete_project / "比賽文件/圖片/拍照畫面.png", screenshot, "#e2a15b")
    confirm(complete_project, "海報", "看過畫面1")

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


def test_mock_main_picture_is_marked_on_the_poster(complete_project: Path) -> None:
    edit(
        complete_project, "圖片說明.md", "架的位置\n示意圖：否", "架的位置\n示意圖：是"
    )
    confirm(complete_project, "圖片說明")

    assert run(complete_project, "make", "育秀盃").returncode == 0
    assert has_mock_mark(open_output(complete_project, "YS24-0099_海報"))


def test_poster_rules(complete_project: Path) -> None:
    edit(complete_project, "基本資料.md", "配色：晴空", "配色：彩虹")
    for old, new in (
        ("中文：拍一下書背，就知道書要放回哪裡", "中文：找書"),
        ("英文：Snap a book spine and see exactly where it belongs", "英文："),
        ("中文：用手機拍下書背", "中文：" + "字" * 17),
        ("英文：Take a photo of the book spine", "英文：Take a 照片 now"),
        ("中文：AI 讀出書名和索書號", "中文：Read the title"),
        ("中文：三秒就知道位置，第一天就能幫忙", "中文：1. 三秒就知道位置"),
        ("中文：一次拍好幾本，自動排出最短路線", "中文：一次拍 *好幾本* 書"),
        ("## 亮點3", "## 亮點4"),
    ):
        edit(complete_project, "海報.md", old, new)
    confirmed = run(complete_project, "check", "育秀盃", "--confirm", "海報")
    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 1
    assert "配色不能是「彩虹」" in result.stdout
    for message in (
        "一句話介紹（中文）：現在 2 字，要 10～24 字",
        "一句話介紹（英文）：還沒有內容",
        "步驟1（中文）：現在 17 字，要 4～16 字",
        "步驟1（英文）：英文裡有中文",
        "步驟2（中文）：這一段要用中文寫",
        "亮點1（中文）只能寫一行，也不能加編號或記號",
        "亮點2（中文）：不能用斜體",
        "不認得標題「亮點4」",
        "亮點3（中文）：還沒有內容",
    ):
        assert message in result.stdout
        # 記錄確認時就先提醒，不用等到檢查。
        assert message in confirmed.stdout


def test_title_that_is_too_long_for_the_poster(complete_project: Path) -> None:
    write_confirmed(complete_project, "作品名稱_中文", "很長的名稱" * 12)

    assert_draft(complete_project, "[海報] 文字太長，一張 A3 放不下")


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
