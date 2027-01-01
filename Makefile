# ZXMines2: Makefile principal (flujo Docker).
#
#   make        -> TAP, TZX y DSK, con y sin pantalla de carga
#   make tap    -> artifacts/zxmines2.tap (cargador BASIC + pantalla de carga + juego)
#   make tzx    -> artifacts/zxmines2.tzx (los mismos bloques que el TAP, con pausas)
#   make dsk    -> artifacts/zxmines2.dsk (disco +3: DISK, el cargador que carga la opción
#                  "Loader" del menú, SCREEN y ZXMINES2)
#   make tap-noscr, tzx-noscr, dsk-noscr
#               -> lo mismo sin pantalla de carga: artifacts/zxmines2-no-loading-screen.*
#                  (cargador BASIC + juego; en el disco, DISK y ZXMINES2)
#   make noscr  -> los tres sin pantalla de carga
#   make screen -> build/screen.scr (solo la pantalla de carga, PNG -> SCR)
#   make image  -> reconstruye la imagen del contenedor (si cambió el Dockerfile)
#   make clean  -> borra build/ y los artefactos
#
# Todo el trabajo (zcc, bas2tap, iDSK y los scripts de tools/) corre dentro del contenedor;
# las fuentes del host se montan en /work.
#
# La cinta reproduce la original de 2003:
#   cargador BASIC (src/bas/loader.bas) | SCREEN$ | CODE en 32768
# La pantalla de carga (de Matriax) se edita en assets/gfx/lscreen.png (256x192, paleta del
# Spectrum) y se convierte a SCR con png2scr.py. El PNG salió con tools/scr2png.py del SCR
# original, el de la cinta de 2003.
# En el disco el cargador es src/bas/disk.bas, que carga la pantalla y el juego por su nombre
# (en disco no vale LOAD "").
# Las versiones sin pantalla de carga, como la cinta original sin pantalla (2003), usan
# src/bas/loader-noscr.bas y src/bas/disk-noscr.bas, que solo cargan el juego.

DOCKER     ?= docker
IMAGE      ?= zxmines2-builder
IMAGE_TAG  ?= latest
IMAGE_REF  := $(IMAGE):$(IMAGE_TAG)

DOCKER_RUN = $(DOCKER) run --rm \
	--user "$$(id -u):$$(id -g)" \
	--volume "$(CURDIR):/work" \
	--workdir /work

ZCC     ?= zcc
BAS2TAP ?= bas2tap
PY      ?= python3
BIN2TAP := tools/bin2tap.py
PNG2SCR := tools/png2scr.py
TAP2TZX := tools/tap2tzx.py
TAP2DSK := tools/tap2dsk.py

NAME  := zxmines2
BUILD := build
OUT   := artifacts

# Juego en C. El original se compilaba con z88dk 1.50 y "+zxansi", que hoy es
# "+zx -clib=ansi" (printf con secuencias ANSI). Se enlaza en 32768 (org por defecto).
SRC_DIR   := src
BAS_DIR   := $(SRC_DIR)/bas
SRC       := $(SRC_DIR)/$(NAME).c
SRC_DEPS  := $(SRC_DIR)/gfxlib.c
# La consola ANSI de z88dk 1.x era de 36 columnas (caracteres de 7 píxeles) con la fuente
# de la ROM, y el juego coloca el texto con esas coordenadas (TextGotoXY). La de ahora es
# de 64 columnas por defecto y trae su propia fuente, así que se fijan ansicolumns=36 y
# ansifont=15616 (0x3D00, el espacio en la fuente de la ROM; ansifont apunta al carácter 32).
ZCC_FLAGS := +zx -clib=ansi -pragma-define:ansicolumns=36 -pragma-define:ansifont=15616 -pragma-define:ansifont_is_packed=0 -O2 -vn
ZCC_LIBS  := -lndos
CODE_ADDR := 32768

SCREEN_PNG := assets/gfx/lscreen.png

GAME_BIN    := $(BUILD)/$(NAME).bin
SCREEN_SCR  := $(BUILD)/screen.scr
GAME_TAP    := $(BUILD)/code.tap
SCREEN_TAP  := $(BUILD)/screen.tap
LOADER_TAP  := $(BUILD)/loader.tap
DISK_TAP    := $(BUILD)/disk.tap
DISK_TAPE   := $(BUILD)/$(NAME)-disk.tap

NOSCR             := $(NAME)-no-loading-screen
LOADER_NOSCR_TAP  := $(BUILD)/loader-noscr.tap
DISK_NOSCR_TAP    := $(BUILD)/disk-noscr.tap
DISK_NOSCR_TAPE   := $(BUILD)/$(NOSCR)-disk.tap

TARGET_TAP  := $(OUT)/$(NAME).tap
TARGET_TZX  := $(OUT)/$(NAME).tzx
TARGET_DSK  := $(OUT)/$(NAME).dsk
TARGET_TAP_NOSCR := $(OUT)/$(NOSCR).tap
TARGET_TZX_NOSCR := $(OUT)/$(NOSCR).tzx
TARGET_DSK_NOSCR := $(OUT)/$(NOSCR).dsk
IMAGE_STAMP := $(BUILD)/.image

.PHONY: all tap tzx dsk noscr tap-noscr tzx-noscr dsk-noscr screen image clean

all: tap tzx dsk noscr
tap: $(TARGET_TAP)
tzx: $(TARGET_TZX)
dsk: $(TARGET_DSK)
noscr: tap-noscr tzx-noscr dsk-noscr
tap-noscr: $(TARGET_TAP_NOSCR)
tzx-noscr: $(TARGET_TZX_NOSCR)
dsk-noscr: $(TARGET_DSK_NOSCR)
screen: $(SCREEN_SCR)

# Reutiliza la imagen ya construida; solo reconstruye si cambió el Dockerfile.
$(IMAGE_STAMP): Dockerfile | $(BUILD)
	$(DOCKER) build -t $(IMAGE_REF) .
	touch $@

image: $(IMAGE_STAMP)

$(BUILD) $(OUT):
	mkdir -p $@

# --- Juego ---
$(GAME_BIN): $(SRC) $(SRC_DEPS) | $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(ZCC) $(ZCC_FLAGS) $(SRC) -o $@ $(ZCC_LIBS)

# --- Pantalla de carga: PNG -> SCR ---
$(SCREEN_SCR): $(SCREEN_PNG) $(PNG2SCR) | $(BUILD) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(PNG2SCR) $< $@

# --- Bloques de cinta ---
$(GAME_TAP): $(GAME_BIN) $(BIN2TAP) | $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(BIN2TAP) $< $@ --addr $(CODE_ADDR) --name $(NAME)

$(SCREEN_TAP): $(SCREEN_SCR) $(BIN2TAP) | $(BUILD) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(BIN2TAP) $< $@ --addr 16384 --name screen

# bas2tap fuerza la extensión .tap, así que no admite un temporal .tap.tmp; si falla,
# se borra la salida para no dejar un TAP a medias.
# -a10: autoarranque en la línea 10; -s: nombre del programa en la cabecera de la cinta.
$(BUILD)/%.tap: $(BAS_DIR)/%.bas | $(BUILD) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(BAS2TAP) -q -a10 -s$(NAME) $< $@ || { rm -f $@; exit 1; }

# --- TAP / TZX ---
# El orden de los bloques es el que espera el cargador: pantalla (si la hay) y luego código.
$(TARGET_TAP): $(LOADER_TAP) $(SCREEN_TAP) $(GAME_TAP) | $(OUT)
	cat $^ > $@.tmp
	mv $@.tmp $@

$(TARGET_TAP_NOSCR): $(LOADER_NOSCR_TAP) $(GAME_TAP) | $(OUT)
	cat $^ > $@.tmp
	mv $@.tmp $@

# El TZX de cada versión sale de su TAP.
$(OUT)/%.tzx: $(OUT)/%.tap $(TAP2TZX) | $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(TAP2TZX) $< $@

# --- DSK (+3) ---
# Se monta una cinta con el cargador de disco y los mismos bloques, y tap2dsk la pasa a
# disco: el primer fichero (el cargador) se llama DISK y el resto conserva su nombre.
$(DISK_TAPE): $(DISK_TAP) $(SCREEN_TAP) $(GAME_TAP)
	cat $^ > $@

$(DISK_NOSCR_TAPE): $(DISK_NOSCR_TAP) $(GAME_TAP)
	cat $^ > $@

$(OUT)/%.dsk: $(BUILD)/%-disk.tap $(TAP2DSK) | $(OUT) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(TAP2DSK) $< $@

clean:
	rm -rf $(BUILD) $(OUT)
