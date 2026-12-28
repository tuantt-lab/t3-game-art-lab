# Spine review on the lantern sample

This sample follows a full Spine review: numeric checks run first, a person marks the exact frames to change, and the assistant edits only those.

![Three versions of a lantern clip: four faults found, the tassel marked, a revision that changes only the tassel](../../docs/assets/review-loop.webp)

*The sample in this repository, at real speed. Version 1 has four deliberate faults, version 2 is clean and has one mark, version 3 changes only the tassel.*

Ask an assistant to fix "the tassel is too stiff" and you often get back a clip where parts you had approved have moved too. This loop holds to three rules:

- **A person decides the look.** The assistant never approves its own work. Handoff requires an approval file made for the exact version being delivered.
- **Only marked areas change.** A mark is a frame range, a part and a note. `compare` checks every frame and reports anything else that moved. A mark covers motion only: a different image, blend mode, size or mesh on the marked part is reported too.
- **Checks run before anyone looks.** Mesh folds, loop seams, single-frame jumps and draw order are tested by number first.

| Step | Who | Result |
| --- | --- | --- |
| 1. Short brief | Person and assistant | Five lines, each one checkable |
| 2. Build or edit | Assistant or artist | A new JSON file; old versions stay |
| 3. `check` | Tool | Faults listed by frame |
| 4. `preview` and `page` | Reviewer | 1× video and a list of changes |
| 5. `brief`, then edit | Assistant | Keys changed inside the marks only |
| 6. `compare` | Tool | Confirmation that the rest did not move |
| 7. `handoff` | Reviewer approves, tool packs | Files with SHA-256 and a list of what is unchecked |

## Check the sample and compare the revision

Run the commands from the repository root with Python 3.11 or newer.

```sh
python scripts/t3lab.py run review-loop/loop check examples/lantern/lantern-v1.json --clip gust --loop
python scripts/t3lab.py run review-loop/loop compare examples/lantern/lantern-v2.json examples/lantern/lantern-v3.json examples/lantern/lantern-v2-marks.json
```

The first command exits with code 1 for four deliberate findings. The second reports that only the marked frames of the tassel changed.

## Preview, mark and hand off

These steps also need a Spine runtime (you download it; it has its own license), Chrome or Edge, and FFmpeg. The `npm` command comes with Node.js. [How to get them](../../lab/tools/spine-preview/README.md)

```sh
npm install --prefix spine-runtime "@esotericsoftware/spine-webgl@~4.2.0"
python scripts/t3lab.py run spine-preview/preview examples/lantern/lantern-v3.json --output review-v3 --runtime spine-runtime/node_modules/@esotericsoftware/spine-webgl/dist/iife/spine-webgl.js
python scripts/t3lab.py run review-loop/loop page examples/lantern/lantern-v3.json --clip gust --loop --preview review-v3 --lang en
```

Open `review-v3/review.html`. Stop on a frame, drag a box around a part, write a note and download the list of changes, or press Approve to download `lantern-v3-approval.json`. Copy that file to the repository root, then:

```sh
python scripts/t3lab.py run review-loop/loop handoff examples/lantern/lantern-v3.json --clip gust --loop --approval lantern-v3-approval.json --images examples/lantern/images --preview review-v3 --output handoff-v3
```

![The review page in a browser with an orange box around the tassel](../../docs/assets/review-page.png)

The approval file records the reviewer's decision for that version. It is not a signature.

[Tiếng Việt](README.md)
