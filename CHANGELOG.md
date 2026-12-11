# Changes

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
