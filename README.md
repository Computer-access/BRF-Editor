# BRF Editor

An accessible braille (BRF) reader, editor and converter for Windows, made for blind users who work with
NVDA or another screen reader. It translates with its own copy of [liblouis](https://liblouis.io), the translator NVDA uses too.

ಅಂಧ ಬಳಕೆದಾರರಿಗಾಗಿ ಬ್ರೈಲ್ (BRF) ಕಡತಗಳನ್ನು ಓದುವ, ತಿದ್ದುವ ಮತ್ತು ಪರಿವರ್ತಿಸುವ ಪ್ರೋಗ್ರಾಂ. NVDA ಬಳಸುವ liblouis ನಿಂದ ಅನುವಾದ.

## ಕನ್ನಡದಲ್ಲಿ: ಬಳಸುವುದು ಹೇಗೆ

- **ಸ್ಥಾಪನೆ:** `BrfEditor-<version>-setup.exe` ಚಲಾಯಿಸಿ. ಅಡ್ಮಿನ್ ಅನುಮತಿ ಬೇಕಿಲ್ಲ.
- **ಮೂಲ ಕೋಡ್‌ನಿಂದ ಚಲಾಯಿಸಲು:** `run.cmd` ಮೇಲೆ ಎಂಟರ್ ಒತ್ತಿ. ಮೊದಲ ಬಾರಿ ಅದು `build.cmd` ಚಲಾಯಿಸಿ ಪ್ಯಾಕೇಜ್‌ಗಳನ್ನು ಸ್ಥಾಪಿಸುತ್ತದೆ (ಇಂಟರ್ನೆಟ್ ಬೇಕು, 64-ಬಿಟ್ Python 3.10 ಅಥವಾ ಹೊಸದು).
- **ಪರೀಕ್ಷೆಗಳು:** `test.cmd`.
- **ಇನ್‌ಸ್ಟಾಲರ್ ಮಾಡಲು:** `installer.cmd` (NSIS 3 ಬೇಕು: `winget install NSIS.NSIS`). ಫಲಿತಾಂಶ `dist\BrfEditor-<version>-setup.exe`.
- **ಸ್ವಚ್ಛಗೊಳಿಸಲು:** `clean.cmd`.
- BRF ತೆರೆಯಿರಿ (Ctrl+O). Ctrl+3 ಒತ್ತಿದರೆ ಬ್ರೈಲ್ ಸಾಲುಗಳು ಕನ್ನಡ ಪದಗಳಾಗಿ ಓದುತ್ತವೆ. Ctrl+1 ಬ್ರೈಲ್ ASCII, Ctrl+2 ಚುಕ್ಕೆಗಳು.
- ಆರು ಕೀಲಿ ಬ್ರೈಲ್ ಟೈಪಿಂಗ್: Ctrl+Shift+K. F D S J K L = ಚುಕ್ಕೆ 1 2 3 4 5 6.
- ಹಲವು ದಾಖಲೆಗಳನ್ನು ಒಮ್ಮೆಗೇ BRF ಮಾಡಲು: Explorer ನಲ್ಲಿ ಆಯ್ಕೆ ಮಾಡಿ, Shift+F10, "Convert to BRF with BRF Editor".
- ಬ್ರೈಲ್ ನೋಟದಲ್ಲಿ ಕನ್ನಡ ಕೀಬೋರ್ಡ್‌ನಿಂದ ಟೈಪ್ ಮಾಡಿದರೆ, ಸಾಲು ಬಿಟ್ಟಾಗ ಅದು ಬ್ರೈಲ್ ಆಗುತ್ತದೆ. ಎಂಬಾಸ್: Ctrl+P.
- ಪೂರ್ಣ ಕನ್ನಡ ಕೈಪಿಡಿ: Help ಮೆನು, Shift+F1 ([docs/user-guide-kn.html](docs/user-guide-kn.html)). ಇಂಗ್ಲಿಷ್ ಕೈಪಿಡಿ: F1 ([docs/user-guide.html](docs/user-guide.html)).

## Features

- **Read BRF and BRL files** in three views: Braille ASCII (Ctrl+1), braille dots (Ctrl+2) and the
  language text (Ctrl+3), where each braille line is back-translated so the screen reader reads words.
  Page, line and cell are always one key away (F2), and Alt+Page Down / Alt+Page Up move by braille page.
- **Type braille** as Braille ASCII, with six keys, or as text of the language (Kannada typed in a braille
  view becomes braille when you leave the line); insert a paragraph as braille (Ctrl+Shift+I); a warning
  when a line is longer than the page, and a layout check before saving.
- **Open PEF and Unicode braille text** as BRF files.
- **Emboss** straight to a braille embosser installed in Windows (Ctrl+P).
- **Check the braille**: pages, lines, cells and layout problems (Ctrl+Shift+F).
- **Edit BRF files** with page setup: cells per line, lines per page, page numbers, indents, headings,
  upper or lower case. The output follows BANA layout (40 x 25, page number at the top right, CR LF,
  form feed after each page), which Duxbury and embossers read.
- **Six-key braille input** from the keyboard (F D S J K L). In a Unicode document the braille you type
  becomes Unicode text of the chosen language, word by word.
- **Documents**: open .txt, .md, .rtf, .docx, .odt, .html and .epub; save .txt, .md, .rtf and .docx;
  export to BRF, BRL, PEF or Unicode braille. Word headings and lists become braille headings and items.
- **Languages**: Kannada, Sanskrit, Hindi, Marathi, Nepali, Telugu, Tamil, Malayalam, Bengali, Gujarati,
  Punjabi, Odia, English UEB grades 1 and 2, English US grades 1 and 2, and any other liblouis table.
  Indic back-translation is corrected for vowel signs, the inherent vowel, a vowel at the start of a word,
  letters swallowed by symbol rules, visarga, decimals, danda and nukta. Tamil gets the punctuation,
  digits and Latin letters its liblouis table lacks. Brackets, quotation marks and % have the same dots in
  every language; `SYMBOLS` in `brfeditor/symbols.py` is the one place to change or add one. Characters no table knows are left out with a warning.
- **Batch conversion** of many documents or a whole folder from the Explorer context menu or Send To,
  with the language, format, page settings and output folder chosen once in Settings.
- **Menus**: File, Edit, View, Braille, Tools and Help, all with keyboard shortcuts.
- **User guide** in English ([docs/user-guide.html](docs/user-guide.html), F1) and Kannada
  ([docs/user-guide-kn.html](docs/user-guide-kn.html), Shift+F1).

## Building

| File | What it does |
| --- | --- |
| `build.cmd` | Finds 64-bit Python, makes `.venv`, installs `requirements.txt`, downloads the liblouis 3.40.0 release (checked with SHA-256) into `data\liblouis`. Only when that fails is it copied from a 64-bit NVDA. |
| `run.cmd` | Builds if needed and starts BRF Editor from the source. Files dropped on it are opened. |
| `test.cmd` | Builds if needed and runs all tests. |
| `installer.cmd` | Build, tests, `BrfEditor.exe` (PyInstaller) and `dist\BrfEditor-<version>-setup.exe` (NSIS 3, `installer\BrfEditor.nsi`). `installer.cmd notest` skips the tests. |
| `clean.cmd` | Removes `.venv`, `build` and `dist`. |

GitHub Actions builds and tests on Windows for every push and pull request and uploads the setup as an artifact.
A tag such as `v1.0.0` (equal to `APP_VERSION` in `brfeditor/config.py`) publishes a release.

## Why Python

The braille work is done by liblouis, which is C. The rest is layout and the user interface: laying out
375 braille pages of Kannada takes 0.17 seconds and back-translating 9,375 braille lines 0.63 seconds.
wxPython uses the native Windows controls, which NVDA reads like any Windows program.

## Licence

GNU GPL version 3 (see LICENSE). liblouis is under the GNU LGPL version 2.1 or later.
