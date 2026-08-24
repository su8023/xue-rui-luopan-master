#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build a quick-reference answer sheet from two archives:
- test.md  (薛睿逻辑课·真题档案库, 92道)
- 真题档案库.md (lunzheng+xingshi 讲义, 493道)

Strategy:
- Each question has a stable identifier (ID, year, exam)
- Pull question stem fingerprint (first 50 chars of stem)
- Keep only questions with 正确答案 (non-未标注)
- Deduplicate by stem fingerprint
- Output: 08-真题答案速查表.md
"""

import re
import os
from collections import OrderedDict

TEST_PATH = r"C:/Users/Alion/桌面文件/test/test.md"
ARCHIVE_PATH = r"C:/Users/Alion/AppData/Local/Temp/xr_research/真题档案库.md"
OUTPUT_PATH = r"C:/Users/Alion/AppData/Local/Temp/xr_research/08-真题答案速查表.md"

# ============================================================
# Parser for test.md
# ============================================================

def parse_test_md(path):
    """
    Parse test.md. Each question has:
    - ## 真题 ID：<id>
    - **来源**: <source>
    - **题型**: <type>
    - **题干**（...）：<stem>
    - **正确答案**: <answer>   (NOT '未标注')
    """
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    # Split by question header lines
    # Header pattern: ## 真题 ID：<something>
    # Could be: "2017 国考·睡前喝牛奶助眠"  or "2024 联考·二手烟→可替宁+儿童智力"
    header_re = re.compile(r"^##\s*真题[ ]?ID[:：]\s*(.+?)\s*$", re.MULTILINE)
    headers = list(header_re.finditer(text))

    questions = []
    for i, m in enumerate(headers):
        block_start = m.end()
        block_end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        block = text[block_start:block_end]
        qid_raw = m.group(1).strip()

        # Extract answer
        ans_match = re.search(r"^-\s*\*\*正确答案\*\*[:：]\s*(.+?)\s*$", block, re.MULTILINE)
        if not ans_match:
            continue
        answer = ans_match.group(1).strip()
        if "未标注" in answer or answer == "":
            continue

        # Extract source
        src_match = re.search(r"^-\s*\*\*来源\*\*[:：]\s*(.+?)\s*$", block, re.MULTILINE)
        source = src_match.group(1).strip() if src_match else ""

        # Extract 题型
        type_match = re.search(r"^-\s*\*\*题型\*\*[:：]\s*(.+?)\s*$", block, re.MULTILINE)
        qtype = type_match.group(1).strip() if type_match else ""

        # Extract stem from "**题干**（...）：" or **题干**：
        # Three possible formats:
        #   1. **题干**（...）：\n  > line1\n  > line2
        #   2. **题干**（...）：\ninline stem text (one paragraph)
        #   3. **题干**：\ninline stem text
        stem = ""
        # Format 1: blockquote
        m1 = re.search(
            r"\*\*题干\*\*[（(].*?[）)]\s*[:：]\s*\n((?:[ \t]*>\s*.*\n?)+)",
            block
        )
        if m1:
            raw = m1.group(1)
            for line in raw.split("\n"):
                m = re.match(r"\s*>\s?(.*)$", line)
                if m is not None:
                    inner = m.group(1).rstrip()
                    if inner:
                        stem += inner + " "
                else:
                    stripped = line.strip()
                    if stripped:
                        stem += stripped + " "
            stem = stem.strip()
        else:
            # Format 2/3/4: stem on same line or next line
            m2 = re.search(
                r"\*\*题干\*\*[（(].*?[）)]\s*[:：]\s*([^\n]+)",
                block
            )
            m3 = re.search(
                r"\*\*题干\*\*[:：]\s*([^\n]+)",
                block
            )
            m_use = m2 or m3
            if m_use:
                stem = m_use.group(1).strip()

        # Fingerprint: first 50 chars of stem (after stripping punctuation/whitespace)
        fingerprint = re.sub(r"\s+", "", stem)[:50]
        if not fingerprint:
            # Fallback: use ID itself
            fingerprint = re.sub(r"\s+", "", qid_raw)[:50]

        questions.append({
            "id": qid_raw,
            "source": "test.md",
            "source_label": "档案库1",
            "type": qtype,
            "stem": stem,
            "fingerprint": fingerprint,
            "answer": answer,
        })

    return questions


# ============================================================
# Parser for 真题档案库.md
# ============================================================

def parse_archive_md(path):
    """
    Parse archive file. Each question has:
    - ## 真题 ID：LZL-XXX（YYYY.<exam>）
    - **出处年份**: <year>
    - **考点标签**: <kaodian>
    - **完整题干**: <stem>
    - **正确答案**: <answer>  (NOT '未标注')
    """
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    header_re = re.compile(r"^##\s*真题[ ]?ID[:：]\s*(.+?)\s*$", re.MULTILINE)
    headers = list(header_re.finditer(text))

    questions = []
    for i, m in enumerate(headers):
        block_start = m.end()
        block_end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        block = text[block_start:block_end]
        qid_raw = m.group(1).strip()

        # Extract answer
        ans_match = re.search(r"^-\s*\*\*正确答案\*\*[:：]\s*(.+?)\s*$", block, re.MULTILINE)
        if not ans_match:
            continue
        answer = ans_match.group(1).strip()
        if "未标注" in answer or answer == "":
            continue

        # Extract year/exam from header like "LZL-001（2020.国考）"
        year_exam_match = re.match(r"(.+?)[（(](\d{4})\.(\S+?)[）)]", qid_raw)
        if year_exam_match:
            year = year_exam_match.group(2)
            exam = year_exam_match.group(3)
        else:
            year = ""
            exam = ""

        # Extract 考点标签
        kaodian_match = re.search(r"^-\s*\*\*考点标签\*\*[:：]\s*(.+?)\s*$", block, re.MULTILINE)
        kaodian = kaodian_match.group(1).strip() if kaodian_match else ""

        # Extract 题型
        tixing_match = re.search(r"^-\s*\*\*题型\*\*[:：]\s*(.+?)\s*$", block, re.MULTILINE)
        qtype = tixing_match.group(1).strip() if tixing_match else ""

        # Extract stem
        stem_section = re.search(
            r"\*\*完整题干\*\*[:：]\s*\n([\s\S]+?)(?=\n\n-|\n---|\Z)",
            block
        )
        if stem_section:
            raw = stem_section.group(1)
            # Strip leading "> " from each line, join into one string
            lines_out = []
            for line in raw.split("\n"):
                # Match "> ..." blockquote lines (with optional leading whitespace)
                m = re.match(r"\s*>\s?(.*)$", line)
                if m is not None:
                    inner = m.group(1).rstrip()
                    if inner:
                        lines_out.append(inner)
                else:
                    # Allow continuation lines (not starting with ">") within blockquote
                    stripped = line.strip()
                    if stripped:
                        lines_out.append(stripped)
            stem = " ".join(lines_out)
        else:
            stem = ""

        # Fingerprint
        fingerprint = re.sub(r"\s+", "", stem)[:50]
        if not fingerprint:
            fingerprint = re.sub(r"\s+", "", qid_raw)[:50]

        questions.append({
            "id": qid_raw,
            "year": year,
            "exam": exam,
            "source": "真题档案库.md",
            "source_label": "档案库2",
            "kaodian": kaodian,
            "type": qtype,
            "stem": stem,
            "fingerprint": fingerprint,
            "answer": answer,
        })

    return questions


# ============================================================
# Main
# ============================================================

def main():
    test_qs = parse_test_md(TEST_PATH)
    archive_qs = parse_archive_md(ARCHIVE_PATH)

    print(f"test.md questions with answers: {len(test_qs)}")
    print(f"真题档案库.md questions with answers: {len(archive_qs)}")

    # Build a combined map keyed by fingerprint
    # Priority: test.md first (higher coverage), then add archive_qs only if new fingerprint
    combined = OrderedDict()
    for q in test_qs:
        fp = q["fingerprint"]
        if fp and fp not in combined:
            combined[fp] = q

    new_from_archive = 0
    for q in archive_qs:
        fp = q["fingerprint"]
        if not fp:
            continue
        if fp not in combined:
            combined[fp] = q
            new_from_archive += 1

    print(f"After dedup: {len(combined)} unique questions (added {new_from_archive} from archive)")

    # Sort by [year, exam, type, id] if year/exam available, else by id
    def sort_key(item):
        q = item[1]
        year = q.get("year", "9999")
        exam = q.get("exam", "")
        kaodian = q.get("kaodian", "") or q.get("type", "")
        qid = q.get("id", "")
        return (year, exam, kaodian, qid)

    sorted_qs = sorted(combined.items(), key=sort_key)

    # Write output
    lines = []
    lines.append("# 真题答案速查表")
    lines.append("")
    lines.append("> 来源：`test.md`（档案库1）+ `真题档案库.md`（档案库2）")
    lines.append(f"> 共 {len(sorted_qs)} 道含答案的真题（按题干指纹去重后）")
    lines.append("> 说明：题干指纹用于判定同一题；同一题去重保留 test.md 优先版本；不同题全部保留。")
    lines.append("")
    lines.append("| 题号/ID | 考试名 | 题干指纹（前50字） | 正确答案 | 考点 | 答案来源 |")
    lines.append("|---------|--------|---------------------|----------|------|----------|")

    for fp, q in sorted_qs:
        qid = q.get("id", "")
        # Construct exam name
        if q.get("year"):
            exam_name = f"{q['year']} {q.get('exam','')}".strip()
        else:
            # From test.md, extract year/exam from id if possible
            m = re.match(r"(\d{4})\s*(.+?)(?:·|$)", qid)
            if m:
                exam_name = f"{m.group(1)} {m.group(2)}".strip()
            else:
                # Use type or id prefix as exam name
                exam_name = qid.split("·")[0] if "·" in qid else qid

        # Stem fingerprint - first 50 chars (no whitespace stripping)
        stem = q.get("stem", "")
        if not stem:
            stem = qid
        fp_display = re.sub(r"\s+", "", stem)[:50]

        answer = q.get("answer", "").replace("|", "\\|")

        # 考点
        kaodian = q.get("kaodian", "") or q.get("type", "")

        source_label = q.get("source_label", "")

        lines.append(f"| {qid} | {exam_name} | {fp_display} | {answer} | {kaodian} | {source_label} |")

    output = "\n".join(lines)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(output)

    print(f"\nOutput written to: {OUTPUT_PATH}")
    print(f"Total lines: {len(sorted_qs)}")

    # Stats
    from collections import Counter
    # Build kaodian distribution
    def main_category(k):
        """Normalize a 考点 label into its main category (top-level chapter or main type)."""
        if not k or k == "(无)":
            return "(无)"
        k = k.strip()
        # Take the part before '·' or ' ' or '/' to get main category
        # e.g., "两句式推理·建立联系·支持" -> "两句式推理"
        # e.g., "第三章·3.1建立联系" -> "第三章·3.1建立联系"
        # e.g., "秒杀思路 1·通过第三者建立联系·削弱" -> "秒杀思路 1·通过第三者建立联系·削弱"
        return k

    kd = []
    for fp, q in sorted_qs:
        k = q.get("kaodian", "") or q.get("type", "") or "(无)"
        k = k.strip()
        if not k:
            k = "(无)"
        kd.append(k)
    counter = Counter(kd)
    print("\n考点分布（完整标签）：")
    for k, v in counter.most_common():
        print(f"  {v:4d}  {k}")

    # Aggregate by main category (top-level chapter from archive, or first segment for test.md)
    def top_level(k):
        if not k or k == "(无)":
            return "(无)"
        # test.md uses two-segment style: "两句式推理·建立联系·支持"
        # or chapter style: "秒杀思路 1·通过第三者建立联系·削弱"
        # archive uses chapter style: "第三章·3.1建立联系"
        # Map both to a unified top-level category
        m = re.match(r"^([^·]+)", k)
        if m:
            return m.group(1).strip()
        return k

    top_counter = Counter(top_level(k) for k in kd)
    print("\n考点分布（顶层类别）：")
    for k, v in top_counter.most_common():
        print(f"  {v:4d}  {k}")

    # Stats by source
    src = Counter(q.get("source_label") for q in combined.values())
    print(f"\n答案来源分布：{dict(src)}")


if __name__ == "__main__":
    main()