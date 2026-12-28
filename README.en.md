# EPG Course Automation

[Open file review](https://ghaaani.github.io/epg-course-automation/) · [Français](README.md)

Prepare a draft course from numbered videos, PDFs and a reviewed chapter plan. The local application keeps a recovery journal so an interruption does not require repeating the entire import.

## Preview without credentials

1. Open the browser demo and choose **English**. **Case to solve** loads a duplicate, a missing document and a PDF outside the module.
2. Pick **To check** to isolate the exceptions. Each one has its own fix: **Keep this one**, **Add this PDF** or **Remove from the list**, and each fix can be undone. **Complete example** shows six validated pairs.
3. Paste filenames or choose your files. The browser checks names only. **Copy the module plan** gives the lessons as text. The CSV and the plan contain those names. Keep real reports private.

Run with `python -m http.server 8000 --directory docs`. The preview follows the review step in [Moodle course restore](https://docs.moodle.org/503/en/Course_restore). Windows performs the complete file checks.

## Windows workflow

Install Python 3.12 or 3.13 with the Windows launcher, Chrome and rclone. Configure a Drive remote with `rclone config`. Use `rclone listremotes --long` to check the account. For optional generated outlines install the Codex CLI and sign in. Open `START_EPG.bat` and keep the terminal open. Choose the built-in demonstration for a credential-free recovery example.

| Mode | Input | Behavior |
| --- | --- | --- |
| Drive → EPG Express | A Drive folder with numbered video files | Reads metadata, proposes an outline and preserves Drive permissions |
| Playlist locale | A local video directory or paired Videos and PDFs subdirectories | Checks associations, uploads approved videos and prepares a draft with supporting resources |

For local mode, a shared base name or full course and lesson code links a document. For example, `EPG_DESIGN_V01_FR.mp4` can match `EPG_DESIGN_V01_Composition.pdf`. A bare number never establishes an association between unrelated titles. Resolve duplicate or missing PDFs before transfer. Check language, titles, chapters and viewing permissions manually.

## Recovery and privacy

Preserve `.epg-course.json` alongside your working files. Select the same account and folder on restart. If you are unsure whether a draft exists, locate its URL on the platform before repeating a write. Restore changed documents or review the new source set before restarting. Local uploads can enable link sharing. Optional outline generation can send filenames and document excerpts to Codex. Do not include confidential material. Publishing, assignments and messaging are separate confirmation steps.

## Architecture and verification

`core.py` handles pairing, file checks and journals. `app.py` renders the review. `pdf_context.py` extracts bounded teaching excerpts. `epg.py` interacts with the platform using a dedicated browser profile. Run `python -m unittest test_course_identity -v` for five regression cases covering a 24-lesson set, changed documents, ambiguous files and incorrect identifiers. Use `python -m unittest discover -v` for the wider suite.

[Security](SECURITY.md) · [Architecture](docs/ARCHITECTURE.md) · [MIT license](LICENSE). The school name and logo remain the property of the school.
