"""海報的 3 組配色。學生用名稱選一組。

field 是上半部的大色塊，accent 是圖形，number 是步驟的數字，paper 是底色，
band 是最下面的色塊。on_ 開頭的是放在那個顏色上的文字。
"""

PALETTES = {
    "晴空": {
        "field": "#1a49c9",
        "on_field": "#ffffff",
        "accent": "#ffc531",
        "paper": "#f3f7ff",
        "ink": "#0d1f4f",
        "number": "#1a49c9",
        "band": "#0d1f4f",
        "on_band": "#ffffff",
    },
    "森林": {
        "field": "#0c5a45",
        "on_field": "#ffffff",
        "accent": "#ff9166",
        "paper": "#f1f8f2",
        "ink": "#0b2f26",
        "number": "#0c5a45",
        "band": "#0b2f26",
        "on_band": "#ffffff",
    },
    "暖陽": {
        "field": "#ffb924",
        "on_field": "#35174d",
        "accent": "#ff7a45",
        "paper": "#fff8ea",
        "ink": "#35174d",
        "number": "#6b2f96",
        "band": "#35174d",
        "on_band": "#ffffff",
    },
}
DEFAULT_PALETTE = "晴空"
