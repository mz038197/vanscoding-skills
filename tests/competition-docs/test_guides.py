"""引導內容的文字。情況的表格在 VC-597 的留言。"""

import re
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from helpers import REPO, outputs, run
from pptx import Presentation
from rotary_helpers import DRAFT, TEMPLATE, TEXTS, make_template, ours

SKILL = REPO / "Teacher/competition-docs"


def poster_message() -> list[str]:
    """請學生確認「海報」的訊息裡，每一個〈〉的內容。"""
    text = (SKILL / "references/yuxiu-texts.md").read_text("utf-8")
    message = text[text.index("> 這是「海報」的內容") :]
    message = message[: message.index("都對請回「同意」")]
    return re.findall(r"〈(.*)〉", message)


@pytest.mark.parametrize(
    ("start", "shown"),
    [
        ("表格：一句話介紹、問題、做法", ["中文", "英文", "來源"]),
        ("表格：每一個方塊", ["圖示", "中文", "英文", "做什麼", "預計", "來源"]),
        ("一條連線一行", ["→", "Test photo", "預計", "來源"]),
        ("一條連線一行", ["兩種流程", "流程名稱"]),
        ("表格：每一個步驟", ["中文", "英文", "預計", "來源"]),
        (
            "表格：每一個判斷",
            ["中文", "英文", "可以", "不行", "不行時做", "再接到", "預計", "來源"],
        ),
        ("表格：圖片重點", ["哪一張圖", "位置", "中文", "英文", "預計"]),
        ("表格：技術", ["用途", "工具", "英文", "來源"]),
        ("表格：測試結果", ["狀態", "數字", "中文", "英文", "沒成功", "來源"]),
        ("表格：接下來", ["時間", "事", "英文", "來源"]),
    ],
)
def test_student_sees_every_field_of_the_poster(start: str, shown: list[str]) -> None:
    (part,) = [part for part in poster_message() if part.startswith(start)]

    assert [word for word in shown if word not in part] == []


@pytest.mark.parametrize(
    "words",
    [
        "再請學生確認 `海報`",
        "先問學生可以少哪一個",
        "改了作品名稱時，照 yuxiu-texts.md 的「學生後來改了答案」",
        "換了截圖時，照 yuxiu-pictures.md",
    ],
)
def test_step_8_says_what_to_confirm_again(words: str) -> None:
    text = (SKILL / "SKILL.md").read_text("utf-8")
    (row,) = [line for line in text.splitlines() if "哪一區放不下" in line]

    assert words in row


def test_new_poster_picture_asks_for_the_places_again() -> None:
    text = (SKILL / "references/yuxiu-pictures.md").read_text("utf-8")
    (line,) = [line for line in text.splitlines() if line.startswith("換過圖片以後")]

    for words in ("換的是海報畫面", "`grid`", "位置", "`海報.md`", "再確認 `海報`"):
        assert words in line


def test_new_picture_asks_for_the_caption_and_the_mock_mark_again() -> None:
    text = (SKILL / "references/yuxiu-pictures.md").read_text("utf-8")
    (line,) = [line for line in text.splitlines() if line.startswith("換過圖片以後")]

    for words in ("「說明」", "「示意圖」", "真的截圖", "再確認 `圖片說明`"):
        assert words in line


def test_student_points_at_cells_and_sees_the_frame() -> None:
    text = (SKILL / "references/yuxiu-pictures.md").read_text("utf-8")
    text = text[text.index("### 海報畫面1、海報畫面2") : text.index("## 確認說明文字")]

    # 先做格子圖，再問，寫好以後再做一次，讓學生看紅框。
    order = [
        "執行 `grid 育秀盃`",
        "從哪一格到哪一格",
        "寫進 `海報.md`",
        "再執行一次 `grid 育秀盃`",
        "紅框",
        "有沒有框到別的東西",
    ]
    places = [text.find(words) for words in order]
    assert -1 not in places and places == sorted(places)
    assert "左上" not in text


@pytest.mark.parametrize("file", ["SKILL.md", "references/folder-format.md"])
def test_guide_says_what_to_do_in_a_sandbox(file: str) -> None:
    text = (SKILL / file).read_text("utf-8")
    (line,) = [line for line in text.splitlines() if "沙箱" in line]

    assert "在沙箱外面再執行一次同一個指令" in line
    assert "結束碼 2" in line or line.startswith("| 2 |")


def test_every_sentence_comes_from_an_answer_of_the_student() -> None:
    text = (SKILL / "references/yuxiu-texts.md").read_text("utf-8")
    write, check = (
        text[text.index(start) : text.index(end)]
        for start, end in (
            ("## 每一段怎麼做", "## 學生不知道的內容"),
            ("## 給學生看以前", "## 順序和大綱"),
        )
    )

    # 字數不夠時問學生，不加字。學生看得到每一句從哪裡來。
    assert "接近字數的上限" not in text
    assert "字數不夠時問學生" in write
    assert "每一句從哪裡來：" in write
    # 找不到原話的句子：刪掉，或先問、先存進共用答案，再寫。
    (rule,) = [line for line in check.splitlines() if "指得出" in line]
    for words in ("每一句", "`共用答案.md`", "刪掉", "先問學生", "再寫"):
        assert words in rule
    assert "英文只翻譯中文" in check


def test_readme_backup_sentence_finds_the_skill() -> None:
    text = (REPO / "README.md").read_text("utf-8")

    assert text.count("「讀 .agents/skills/competition-docs/SKILL.md，") == 2
    assert "專案裡沒有 `.agents/skills/competition-docs` 時" in text
    assert "If the project has no `.agents/skills/competition-docs`" in text
    assert "把 `.agents` 換成 `.claude`" in text
    assert "change `.agents` to `.claude`" in text
    assert "範圍時選 **Project**" in text and "Select **Project**" in text


# 育秀盃的報名和上傳。


def test_upload_steps_name_every_file_the_program_makes(complete_project: Path) -> None:
    text = (SKILL / "references/yuxiu-signup.md").read_text("utf-8")
    named = set(re.findall(r"〈競賽編號〉_([^`\\]+)`", text))

    assert run(complete_project, "make", "育秀盃").returncode == 0
    made = outputs(complete_project)

    assert {name.partition("_")[2] for name in made} == named


def test_student_types_the_private_data_and_presses_the_buttons() -> None:
    text = (SKILL / "references/yuxiu-signup.md").read_text("utf-8")
    (rule,) = [line for line in text.splitlines() if line.startswith("- **學生自己填")]

    for words in ("密碼", "不問、不填、不存", "同意書", "「確定送出」", "「上傳」"):
        assert words in rule
    assert "沒有實際試過" in text


# 扶輪盃的引導內容要和小程式一樣。


def rotary_guide() -> str:
    return (SKILL / "references/rotary-texts.md").read_text("utf-8")


@pytest.fixture(scope="module")
def new_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    project = tmp_path_factory.mktemp("new")
    assert run(project, "init", "扶輪盃").returncode == 0
    return project


def test_rotary_guide_has_the_fields_and_limits_of_the_program(
    new_project: Path,
) -> None:
    guide = re.findall(r"^### \d\. (\S+?)（(.+)）$", rotary_guide(), re.MULTILINE)
    program = {}
    for path in (new_project / "比賽文件/扶輪盃/文字").iterdir():
        note = path.read_text("utf-8").removeprefix("<!-- ").split("。")[0]
        name, limit = note.removesuffix(" -->\n").split("，", 1)
        assert name == path.stem
        program[name] = limit

    assert [name for name, _ in guide] == list(TEXTS)
    assert dict(guide) == program


def test_rotary_guide_has_the_pictures_of_the_program(new_project: Path) -> None:
    template = (new_project / "比賽文件/扶輪盃/圖片說明.md").read_text("utf-8")
    rows = re.findall(r"^\| (架構圖|成果圖\d) \|", rotary_guide(), re.MULTILINE)

    assert rows == re.findall(r"^## (.+)$", template, re.MULTILINE)
    assert "30 字內。" in template and "說明 30 字內" in rotary_guide()


@pytest.mark.parametrize(
    ("result", "poster", "step"),
    [
        ("成果圖1", "海報畫面1", "使用者給作品東西的那一步"),
        ("成果圖2", "海報畫面2", "使用者看到 AI 的結果的那一步"),
    ],
)
def test_rotary_guide_reuses_the_picture_of_the_same_step(
    result: str, poster: str, step: str
) -> None:
    yuxiu_guide = (SKILL / "references/yuxiu-pictures.md").read_text("utf-8")

    assert re.search(rf"^\| {result} \|.*{step}", rotary_guide(), re.MULTILINE)
    assert re.search(rf"^\| {poster} \| {step}", yuxiu_guide, re.MULTILINE)
    assert f"- {result} 用{poster} 的檔案。" in rotary_guide()


def drawing_guide() -> tuple[str, str, str]:
    """請學生自己畫架構圖：訊息前面的規則、給學生的訊息，和用育秀盃的圖的那一段。"""
    part = rotary_guide().split("### 架構圖")[1].split("### 成果圖1")[0]
    reuse, drawing = part.split("其他情況請學生自己畫。")
    rule, message = drawing.split("> 現在準備「架構圖」。")
    return rule, message, reuse


# 情況的表格在 VC-594 的留言，一列一個。
@pytest.mark.parametrize(
    ("start", "words"),
    [
        ("- 3 個以下：", ["橫的一排，由左到右：〈每一個方塊〉"]),
        (
            "- 4 個以上：",
            ["兩排", "第一排由左到右：〈前一半", "第二排在下面，由右到左：〈其他"],
        ),
        ("- 4 個以上：", ["單數時第一排多一個"]),
        ("一排太長時", ["同一個名稱只列一次"]),
        (
            "> 1. 〈上面選的那一句〉",
            ["每個方塊只畫一次", "箭頭畫回同一個方塊", "字要大"],
        ),
        ("一排太長時", ["照箭頭裡第一次出現的順序", "放進下面訊息的第 1 點"]),
        ("> 1. 〈上面選的那一句〉", ["箭頭只照上面的清單畫"]),
    ],
)
def test_rotary_guide_says_how_to_arrange_the_architecture_picture(
    start: str, words: list[str]
) -> None:
    rule, message, _ = drawing_guide()
    (line,) = [x for x in (rule + message).splitlines() if x.startswith(start)]

    places = [line.find(word) for word in words]
    assert -1 not in places and places == sorted(places)


def test_rotary_guide_does_not_arrange_the_picture_of_yuxiu() -> None:
    assert not re.search("一排|兩排", drawing_guide()[2])


def test_rotary_guide_confirms_every_name_that_the_program_knows(
    new_project: Path,
) -> None:
    result = run(new_project, "check", "扶輪盃", "--confirm", "沒有這個名稱")
    known = result.stderr.split("可以確認的名稱是：")[1].strip().rstrip("。")

    names = re.findall(r"`check 扶輪盃 --confirm (\S+)`", rotary_guide())

    assert names == known.split("、")


def test_rotary_only_student_answers_11_topics(new_project: Path) -> None:
    progress = (new_project / "比賽文件/進度.md").read_text("utf-8")
    items = re.findall(r"^- \[ \] (.+)$", progress, re.MULTILINE)
    topics = [i for i in items if "（育秀盃）" not in i and i != "一句話"]
    questions = (SKILL / "references/questions.md").read_text("utf-8")

    assert len(topics) == 11
    assert "回答 11 題" in rotary_guide()
    assert "改成「共 11 題」" in questions


# 扶輪盃的報名。


def rotary_signup() -> str:
    return (SKILL / "references/rotary-signup.md").read_text("utf-8")


def test_concept_page_has_the_three_required_parts() -> None:
    page = rotary_signup().split("```")[1]

    titles = [part.splitlines()[0] for part in page.strip().split("\n\n")]
    assert titles == ["專案標題", "痛點目的", "運作流程"]


def test_student_fills_the_sign_up_data_and_hands_it_in() -> None:
    lines = rotary_signup().splitlines()
    (rule,) = [line for line in lines if line.startswith("- **學生自己填")]

    for words in ("姓名", "學號", "電話", "簽名", "不問、不填、不存"):
        assert words in rule
    # 學生加上名字的那一份不在專案裡，所以 Coding Agent 不會讀到。
    (names,) = [line for line in lines if "要不要寫隊伍和組員" in line]
    assert "「另存新檔」" in names and "專案外面" in names


def test_no_sign_up_is_written_down_and_stops_the_poster() -> None:
    record = "扶輪盃報名：不能報名"
    section = rotary_signup().split("## 老師說不能報名\n")[1].split("\n## ")[0]
    skill = (SKILL / "SKILL.md").read_text("utf-8")
    resume = skill.split("### 接著做\n")[1].split("\n## ")[0]

    assert record in section and "不做扶輪盃的海報" in section
    # 先看這一行，才問有沒有報名。
    assert resume.index(record) < resume.index("學生說要報名扶輪盃")
    (offer,) = [line for line in skill.splitlines() if "要接著做扶輪盃嗎" in line]
    assert record in offer
    assert record in (SKILL / "references/folder-format.md").read_text("utf-8")


def test_final_message_and_checklist_have_the_same_dates(rotary_project: Path) -> None:
    run(rotary_project, "make", "扶輪盃")
    path = rotary_project / "比賽文件/扶輪盃/最後的清單.md"
    checklist = path.read_text("utf-8").split("## 之後的日期")[1]
    message = rotary_guide().split("> 重要日期：")[1].split("\n\n")[0]

    def dates(text: str) -> list[str]:
        return re.findall(r"2027-\d\d-\d\d", text)

    assert dates(message) == dates(checklist) != []
    assert "我沒有資料" not in rotary_guide()


def stop_rows() -> dict[str, list[str]]:
    """小程式停下來的表格：每一列要找的字。"""
    table = rotary_guide().split("| 小程式說 | 告訴學生 |")[1].split("\n\n")[0]
    cells = [line.split("|")[1].strip() for line in table.splitlines()[2:]]
    return {cell: re.findall(r"「(.+?)」", cell) for cell in cells if "「" in cell}


def change_in_powerpoint(path: Path, case: str) -> None:
    presentation = Presentation(path)
    slide = presentation.slides[0]
    if case == "edited":
        ours(slide, "研究題目").text_frame.text = "自己改的題目"
    elif case == "picture":
        ours(slide, "架構圖").crop_left = 0.2
    elif case == "copy":
        copied = deepcopy(ours(slide, "研究題目")._element)
        slide.shapes._spTree.append(copied)
    presentation.save(path)


def folder_format_stops() -> list[str]:
    """folder-format.md 的「扶輪盃」裡，小程式停下來的每一種情況。"""
    text = (SKILL / "references/folder-format.md").read_text("utf-8")
    table = text.split("結束碼是 2，不改任何檔案：")[1].split("\n\n")[1]
    return [line.split("|")[1].strip() for line in table.splitlines()[2:]]


@pytest.mark.parametrize(
    ("case", "words", "row"),
    [
        ("missing", "裡沒有扶輪盃的 pptx", "沒有 pptx"),
        ("two", "不知道要填哪一個", "兩個以上的 pptx"),
        ("version", "認得的版本不一樣", "版本不對"),
        ("broken", "檔案可能壞了", "打不開 pptx"),
        pytest.param(
            "open",
            "正在使用它",
            "正在使用檔案",
            marks=pytest.mark.skipif(
                sys.platform != "win32", reason="只有 Windows 會鎖住打開的檔案"
            ),
        ),
        ("edited", "在 PowerPoint 裡改過", "填的文字在 PowerPoint 裡改過"),
        ("picture", "在 PowerPoint 裡換過或裁切過", "圖片在 PowerPoint 裡換過"),
        ("copy", "在 PowerPoint 裡做的複本", "做的複本"),
    ],
)
def test_guides_have_one_row_for_each_stop(
    rotary_project: Path, case: str, words: str, row: str
) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    if case == "missing":
        path.unlink()
    elif case == "two":
        make_template(path.with_name(DRAFT))
    elif case == "version":
        make_template(path, slides=2)
    elif case == "broken":
        path.write_bytes(b"not a pptx")
    elif case != "open":
        assert run(rotary_project, "make", "扶輪盃").returncode == 0
        change_in_powerpoint(path, case)

    if case == "open":
        with path.open("rb"):
            result = run(rotary_project, "make", "扶輪盃")
    else:
        result = run(rotary_project, "make", "扶輪盃")

    assert result.returncode == 2
    found = [
        phrases
        for phrases in stop_rows().values()
        if any(phrase in result.stderr for phrase in phrases)
    ]
    assert len(found) == 1 and words in found[0]
    assert len([line for line in folder_format_stops() if row in line]) == 1


def test_guides_have_the_stops_that_are_hard_to_make() -> None:
    source = "".join(
        (SKILL / f"scripts/{name}.py").read_text("utf-8")
        for name in ("rotary_pptx", "competition_docs")
    )
    phrases = [phrase for row in stop_rows().values() for phrase in row]
    for words, row in (
        ("剛好被存過", "剛好被存過"),
        ("不能讀或寫", "正在使用檔案"),
        ("產生的 pptx 不對", "產生的 pptx 不對"),
    ):
        assert words in source and words in phrases
        assert len([line for line in folder_format_stops() if row in line]) == 1


def test_rotary_guide_does_not_repeat_the_file_name() -> None:
    guide = rotary_guide()

    assert "make 印出的檔名" not in guide and "小程式列的檔名" not in guide
    assert "不說出 pptx 的檔名" in guide
    final = guide[guide.index("> 扶輪盃的海報填好了") :].splitlines()[0]
    assert "`比賽文件`" in final and "「草稿_」" in final


def test_rotary_guide_does_not_ask_for_the_text_of_a_copy() -> None:
    (row,) = [line for line in rotary_guide().splitlines() if "做的複本」 |" in line]

    for words in ("刪掉", "新的文字方塊", "不要請學生貼"):
        assert words in row


def test_rotary_only_does_not_skip_a_text_for_a_yuxiu_topic() -> None:
    rules = [line for line in rotary_guide().splitlines() if line.startswith("- ")]
    (rule,) = [line for line in rules if "一直是 `[ ]`" in line]

    for words in ("「比賽：」只有扶輪盃", "（育秀盃）", "「資料」", "不因為"):
        assert words in rule


def test_guides_say_what_making_again_changes() -> None:
    text = (SKILL / "references/folder-format.md").read_text("utf-8")
    (rule,) = [line for line in text.splitlines() if "只換掉自己加的圖形" in line]

    for words in ("位置、大小", "移動過", "都會留著"):
        assert words in rule


def test_skill_starts_both_competitions_and_protects_the_pptx() -> None:
    text = (SKILL / "SKILL.md").read_text("utf-8")
    description = re.search(r"^description: (.+)$", text, re.MULTILINE)

    assert description
    for name in ("育秀盃", "扶輪盃"):
        assert f"「我要準備{name}」" in description[1]
    assert "扶輪盃的海報還在準備" not in text
    (rule,) = [line for line in text.splitlines() if line.startswith("- **不讀扶輪盃")]
    for words in (".pptx", "不打開", "轉檔", "截圖", "不問學生組別、學校和組員"):
        assert words in rule


def test_every_linked_reference_exists() -> None:
    for path in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]:
        for link in re.findall(r"\]\((?!https?:)([^)#]+)\)", path.read_text("utf-8")):
            assert (path.parent / link).is_file(), f"{path.name}: {link}"


def test_readme_says_how_to_start_each_competition() -> None:
    text = (REPO / "README.md").read_text("utf-8")

    for sentence in ("「我要準備扶輪盃」", "「我要準備育秀盃和扶輪盃」"):
        assert text.count(sentence) == 2
