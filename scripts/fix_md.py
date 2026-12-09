"""修正文章 Markdown 裡容易壞掉的寫法（由 GitHub Actions 在新文章推上來後自動執行）。

- 連結文字中的半形「|」會讓 kramdown 把整行當成表格，改成「–」。
"""
import re, sys

LINK = re.compile(r"\[([^\]\n]*\|[^\]\n]*)\]\(")

for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as f:
        text = f.read()
    fixed = LINK.sub(lambda m: "[" + re.sub(r"\s*\|\s*", " – ", m.group(1)) + "](", text)
    if fixed != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(fixed)
        print(f"已修正連結文字中的 |：{path}")
