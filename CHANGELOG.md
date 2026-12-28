# Changes

## 2.6.0 (unreleased)

- The Applications key, Shift+F10 and a right click open a menu of BRF Editor in the text: cut, copy and paste,
  speak the line, word, dots or letter, the three views, insert text in braille, back-translate, show in braille,
  export, six-key input, page break, find, go to page and where am I, each with its key. Before, there was only
  the small menu of Windows (cut, copy, paste). The menu opens at the cursor.
- The list of languages and the list of documents to convert have such a menu too.

## 2.5.0

- The setup is made with NSIS (installer\BrfEditor.nsi) instead of Inno Setup. It installs for you only or
  for everyone, has plain check boxes for its options, removes an earlier Inno Setup install first, and can
  be run silently (/S /CurrentUser or /AllUsers). installer.cmd needs NSIS 3 (winget install NSIS.NSIS).
- Settings (preferences), General: "Speak letters in the language when moving with the arrow keys" is one
  option for both the Braille ASCII and the Braille dots views; six-key typing has its own option.

## 1.2.0

- The letter of the language is spoken for the cell at the cursor when you move left or right in braille, and
  for each cell typed with six-key input (ಕ for ⠅, ಆ for a vowel sign, "halant", "number sign"). F8 speaks it
  too. A setting turns it off.
- The number sign is also the letter ಣ ण ண: inside a word it is now read as the letter (ಗುಣಿ, ಕಾಣದ, ಹಣ್ಣು), not as
  a number. ಣ with a halant (ಣ್ಣ, ಣ್ವ) is read correctly in Kannada.
- Numbers like 10-20 and a bracket closing after a number, (5), are read correctly.

## 1.1.0

- Typing works in a new BRF file; typing in the language view moves to Braille ASCII.
- Text of the language typed or pasted in a braille view becomes braille; a BRF file only holds braille.
- Open PEF files and Unicode braille .txt files; UTF-16 BRF files.
- Emboss to a braille embosser (Ctrl+P).
- Insert text in braille (Ctrl+Shift+I); braille information and layout problems (Ctrl+Shift+F);
  a warning when a typed line is longer than the page; layout check before saving.
- Settings: speak the dots of the cell on left and right; translate typed text. Access keys fixed.
- Back-translation fixes: ऋ at the start of a word, ಳೂ, ಖ before punctuation, decimal numbers,
  ? after a number, Marathi full stop, Odia danda, letters with nukta typed in two parts.
- Tamil: punctuation, digits and Latin letters added to ta.tbl; ன, : and ) read back correctly.
- Characters a table cannot write are left out with a warning instead of being written as codes.
- Full user guide in English and in Kannada (Help, F1 and Shift+F1).

## 1.0.0

First version: BRF reading in three views, BRF editing with page setup, six-key braille input,
documents (txt, md, rtf, docx, odt, html, epub), export to BRF, BRL, PEF and Unicode braille,
17 languages through liblouis with corrected Indic back-translation, batch conversion from the
Explorer context menu and Send To, build, run, test and installer scripts.
