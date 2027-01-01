#!/bin/sh
bas2tap -a10 -szxmines2 ../src/bas/loader.bas loader.tap
cat loader.tap zxmines2-loadscr.tap zxmines2-mcblock.tap > zxmines2-loading-screen.tap
