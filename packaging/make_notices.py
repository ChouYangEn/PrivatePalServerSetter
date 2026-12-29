"""產生安裝檔要附的 THIRD-PARTY-NOTICES.txt：列出一起散布的第三方軟體與授權。

    python packaging/make_notices.py 內附Python的資料夾 輸出檔 --version X.Y --python-build 名稱

安裝檔裡的第三方軟體只有 CPython（python-build-standalone 的版本）、編進它裡面的函式庫，以及 Lucide 圖示。
帕魯伺服器、SteamCMD、Tailscale 都不在安裝檔裡，是使用者安裝時從官方網站下載的。
"""
from __future__ import annotations

import argparse
from pathlib import Path

RULE = "=" * 78

# Licenses of libraries compiled into the CPython build (python-build-standalone's install_only archive keeps
# only CPython's LICENSE.txt). Apache-2.0's full text is taken from the copy pip ships.
BUILT_IN = [
    ("OpenSSL 3 (libcrypto-3-x64.dll, libssl-3-x64.dll)",
     "Copyright (c) 1998-2025 The OpenSSL Project Authors\n"
     "Copyright (c) 1995-1998 Eric A. Young, Tim J. Hudson\nAll rights reserved.\n\n"
     "Licensed under the Apache License, Version 2.0 (the full text follows at the end of this section).\n"
     "Source: https://www.openssl.org/source/", "apache"),
    ("SQLite (sqlite3.dll)",
     "The author disclaims copyright to this source code. In place of a legal notice, here is a blessing:\n"
     "    May you do good and not evil.\n    May you find forgiveness for yourself and forgive others.\n"
     "    May you share freely, never taking more than you give.\n"
     "SQLite is in the public domain: https://www.sqlite.org/copyright.html", None),
    ("zlib (zlib1.dll)",
     "Copyright (C) 1995-2024 Jean-loup Gailly and Mark Adler\n\n"
     "This software is provided 'as-is', without any express or implied warranty. In no event will the\n"
     "authors be held liable for any damages arising from the use of this software.\n\n"
     "Permission is granted to anyone to use this software for any purpose, including commercial\n"
     "applications, and to alter it and redistribute it freely, subject to the following restrictions:\n\n"
     "1. The origin of this software must not be misrepresented; you must not claim that you wrote the\n"
     "   original software. If you use this software in a product, an acknowledgment in the product\n"
     "   documentation would be appreciated but is not required.\n"
     "2. Altered source versions must be plainly marked as such, and must not be misrepresented as being\n"
     "   the original software.\n"
     "3. This notice may not be removed or altered from any source distribution.", None),
    ("libffi (libffi-8.dll)",
     "Copyright (c) 1996-2024 Anthony Green, Red Hat, Inc and others.\n\n" + "MIT", None),
    ("XZ Utils / liblzma (in _lzma.pyd)",
     "Copyright (C) The XZ Utils authors and contributors\n\n" + "0BSD", None),
    ("mpdecimal / libmpdec (in _decimal.pyd)",
     "Copyright (c) 2008-2024 Stefan Krah. All rights reserved.\n\n" + "BSD2", None),
    ("Expat (in pyexpat.pyd)",
     "Copyright (c) 1998-2000 Thai Open Source Software Center Ltd and Clark Cooper\n"
     "Copyright (c) 2001-2025 Expat maintainers\n\n" + "MIT", None),
]

MIT = """Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute,
sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES
OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE."""

ZERO_BSD = """Permission to use, copy, modify, and/or distribute this software for any purpose with or without
fee is hereby granted.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS
SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE
AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT,
NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF
THIS SOFTWARE."""

BSD2 = """Redistribution and use in source and binary forms, with or without modification, are permitted
provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions
   and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice, this list of
   conditions and the following disclaimer in the documentation and/or other materials provided
   with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR
IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND
FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR
CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE
USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE."""

BODIES = {"MIT": MIT, "0BSD": ZERO_BSD, "BSD2": BSD2}


def section(title: str, body: str) -> str:
    return f"\n{RULE}\n{title}\n{RULE}\n\n{body.rstrip()}\n"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("python_dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--version", required=True)
    ap.add_argument("--python-build", required=True)
    a = ap.parse_args()
    py = a.python_dir
    # Apache-2.0 全文取自 pip 附的那份；所以要在 build.ps1 刪掉 pip 之前執行
    apache = next(iter(sorted((py / "Lib" / "site-packages").glob("pip-*.dist-info/licenses/**/packaging/LICENSE.APACHE"))))
    out = [f"PrivatePalServerSetter {a.version} - third-party notices for the Windows installer\n{RULE}\n\n"
           "The installer contains PrivatePalServerSetter itself (app\\, see LICENSE.md) and CPython 3.11 for Windows\n"
           "x64 (python\\): the python-build-standalone build (https://github.com/astral-sh/python-build-standalone,\n"
           f"{a.python_build}) with unused parts removed (pip, tests, headers), under the PSF License Agreement.\n\n"
           "Not included: Palworld Dedicated Server, SteamCMD, Tailscale and the Microsoft runtimes. They are downloaded\n"
           "from their official sites during setup and keep their own terms.\n",
           section("CPython - python\\LICENSE.txt", read(py / "LICENSE.txt"))]
    for title, text, extra in BUILT_IN:
        body = text
        for key, full in BODIES.items():
            if body.endswith("\n\n" + key):
                body = body[: -len(key)] + full
        if extra == "apache":
            body += "\n\n" + read(apache)
        out.append(section(f"Built into CPython: {title}", body))
    for terms in (py / "tcl" / "tcl8.6" / "license.terms", py / "tcl" / "tk8.6" / "license.terms"):
        if terms.is_file():
            out.append(section(f"Tcl/Tk - {terms.relative_to(py).as_posix()}", read(terms)))
    icons = Path(__file__).resolve().parent / "art" / "icons" / "LICENSE"
    out.append(section("Lucide icons - app\\palsetter\\assets\\icons.json", read(icons)))
    a.out.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\r\n")


if __name__ == "__main__":
    main()
