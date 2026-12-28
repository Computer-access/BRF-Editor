liblouis - braille translator and back-translator

BRF Editor uses liblouis to translate text into braille and braille back into text.
This folder holds liblouis.dll (64-bit) and the braille tables (tables\).

liblouis is free software: you can redistribute it and/or modify it under the
terms of the GNU Lesser General Public License as published by the Free Software
Foundation, either version 2.1 of the License, or (at your option) any later version.

Home page and source code: https://liblouis.io  -  https://github.com/liblouis/liblouis

You may replace liblouis.dll and the tables folder with a newer 64-bit release of
liblouis; BRF Editor loads them when it starts. NVDA is not needed: BRF Editor uses
the liblouis in this folder also when NVDA, which has its own copy, is installed.
