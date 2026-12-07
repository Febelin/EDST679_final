#!/usr/bin/env python3
"""Convert a youtube-comment-downloader JSONL dump into ANNOTATION_SHEET format.

The Reddit sheet's unit is one submission plus its whole comment tree, so a
YouTube video maps onto exactly one thread: the video is the POST row, every
top-level comment sits at depth 0, and every reply at depth 1.  YouTube allows
only one level of nesting, so depth never exceeds 1 - unlike the Reddit corpus,
which reaches depth 7.

Columns are ANNOTATION_SHEET's, in its order, including the legacy `C_inferred`
spelling (schema.LEGACY_RENAMES maps it to C_other on load, so the harness reads
this file without a shim).  The 23 coding columns are left empty for the coder.

YouTube carries four fields the Reddit schema has nowhere to put - votes, time,
author and channel.  Dropping them would cost the reach proxy and the per-thread
date that RESEARCH_PLAN asks for, so they go to a sidecar keyed by comment_id
rather than into the sheet, which keeps the sheet byte-compatible with the
Reddit one.

    python3 youtube_comments/yt_to_annotation_sheet.py <dump.json> [--video-title "..."]
"""
import argparse
import csv
import json
import os
import re
import sys

COLUMNS = [
    "seq", "thread_no", "row_type", "reply_path", "depth", "reply_to", "text",
    "parent_text", "word_count", "is_deleted", "is_bot", "comment_id", "to_code",
    "EXCL", "REF_individual", "REF_dynamic", "REF_esl", "REF_loyalty",
    "REF_surveil", "REF_meta", "REF_unclear", "C", "C_verifiable", "C_inferred",
    "C_group", "C_selftime", "C_hypo", "C_mediated", "A", "A_dir", "R",
    "R_brand", "R_politic", "R_system", "R_lateral", "note",
]
CODE_COLUMNS = COLUMNS[13:]
TOP_PARENT_TEXT = "(replies to the post itself - see the POST row at the top of this thread)"


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError as e:
                sys.exit("line %d is not valid JSON: %s" % (n, e))
    return rows


def blank_row():
    return dict.fromkeys(COLUMNS, "")


def convert(dump_path, video_title=None):
    rows = read_jsonl(dump_path)
    video_id = re.sub(r"_comments$", "", os.path.splitext(os.path.basename(dump_path))[0])

    # Paginated YouTube scrapes overlap at page boundaries, so the same cid can
    # appear more than once (181 times in the osxr7xSxsGo dump).  Left in, every
    # count downstream is inflated and one duplicated parent re-emits its whole
    # reply list.  cid is YouTube's own identifier, so first-wins is safe.
    seen, deduped = set(), []
    for r in rows:
        if r["cid"] in seen:
            continue
        seen.add(r["cid"])
        deduped.append(r)
    n_dup = len(rows) - len(deduped)
    rows = deduped

    # A reply's cid is "<parent cid>.<reply id>"; that dot is the only link back
    # to the parent in this export, so the tree is rebuilt from it rather than
    # trusting the `reply` boolean, which is redundant and could disagree.
    tops = [r for r in rows if "." not in r["cid"]]
    replies = {}
    for r in rows:
        if "." in r["cid"]:
            replies.setdefault(r["cid"].split(".", 1)[0], []).append(r)

    orphans = [c for c in replies if not any(t["cid"] == c for t in tops)]
    if orphans:
        print("warning: %d replies whose parent comment is not in the dump; "
              "they are emitted at depth 0" % sum(len(replies[c]) for c in orphans))

    out, seq = [], 1

    post = blank_row()
    post.update({
        "seq": seq, "thread_no": 1, "row_type": "POST", "reply_path": "-",
        "depth": "-1", "reply_to": "-",
        "text": "[VIDEO] %s\n\n[URL] https://www.youtube.com/watch?v=%s" % (
            video_title or "(title not present in the comment dump - fill in)", video_id),
        "parent_text": "", "word_count": len((video_title or "").split()),
        "is_deleted": "0", "is_bot": "0", "comment_id": video_id, "to_code": "0",
    })
    out.append(post)
    seq += 1

    sidecar = []
    for i, top in enumerate(tops, 1):
        kids = replies.get(top["cid"], [])
        for j, item in enumerate([top] + kids):
            is_reply = j > 0
            row = blank_row()
            row.update({
                "seq": seq, "thread_no": 1, "row_type": "COMMENT",
                "reply_path": "%d.%d" % (i, j) if is_reply else str(i),
                "depth": "1" if is_reply else "0",
                "reply_to": top["author"] if is_reply else "[POST]",
                "text": item["text"],
                "parent_text": top["text"] if is_reply else TOP_PARENT_TEXT,
                "word_count": len((item["text"] or "").split()),
                # This export has no tombstone marker for either, unlike the
                # Reddit scraper - so these are asserted 0, not measured 0.
                "is_deleted": "0", "is_bot": "0",
                "comment_id": item["cid"], "to_code": "1",
            })
            out.append(row)
            sidecar.append({
                "comment_id": item["cid"], "author": item["author"],
                "channel": item["channel"], "votes": item["votes"],
                "replies": item["replies"], "time": item["time"],
                "time_parsed": item["time_parsed"], "heart": item["heart"],
                "video_id": video_id,
            })
            seq += 1

    return out, sidecar, video_id, len(tops), len(rows) - len(tops), n_dup


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump")
    ap.add_argument("--video-title", default=None,
                    help="the comment dump does not contain it; supply it to fill the POST row")
    ap.add_argument("--outdir", default=None, help="default: next to the dump")
    a = ap.parse_args()

    out, sidecar, vid, n_top, n_rep, n_dup = convert(a.dump, a.video_title)
    outdir = a.outdir or os.path.dirname(os.path.abspath(a.dump))
    sheet = os.path.join(outdir, "%s_ANNOTATION_SHEET.csv" % vid)
    meta = os.path.join(outdir, "%s_metadata.csv" % vid)

    with open(sheet, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(out)
    with open(meta, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sidecar[0]))
        w.writeheader()
        w.writerows(sidecar)

    print("video      : %s" % vid)
    if n_dup:
        print("duplicates : %d rows dropped (same cid seen twice in the dump)" % n_dup)
    print("top-level  : %d   replies: %d   rows: %d (1 POST + %d COMMENT)"
          % (n_top, n_rep, len(out), len(out) - 1))
    print("sheet      : %s" % sheet)
    print("metadata   : %s" % meta)
    if not a.video_title:
        print("\nNOTE: the POST row's title is a placeholder - the comment dump does "
              "not carry it.\n      Re-run with --video-title \"...\" to fill it in.")


if __name__ == "__main__":
    main()
