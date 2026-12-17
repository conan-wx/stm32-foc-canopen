CROSS ?= arm-none-eabi-
ARMCC = $(CROSS)gcc
ARMSIZE = $(CROSS)size
SRC = ../../程序源码
DIR = ../../build/核内试验
# Overrides are only needed for an extracted or non-system newlib package.
ARM_INC ?=
ARM_LIB ?=
FLAGS = -std=c11 -Wall -Wextra -Werror -fno-fast-math
CORE = sil.c $(SRC)/foc.c $(SRC)/node.c
.PHONY: all
all: $(DIR)/闭环核内试验.elf $(DIR)/host_eval
$(DIR):
	mkdir -p "$@"
$(DIR)/host_eval: host.c $(CORE) sil.h $(SRC)/servo.h | $(DIR)
	$(CC) $(FLAGS) -O2 host.c $(CORE) -lm -o "$@"
$(DIR)/闭环核内试验.elf: arm.c $(CORE) sil.h $(SRC)/servo.h ../startup.c ../g431.ld | $(DIR)
	$(ARMCC) $(FLAGS) -mcpu=cortex-m4 -mthumb -mfloat-abi=soft -Os -ffreestanding -fno-builtin -ffunction-sections -fdata-sections $(ARM_INC) $(ARM_LIB) -Dfw_main=sil_main -Dsystick_isr=sil_unexpected_tick -nostdlib -T../g431.ld ../startup.c arm.c $(CORE) -Wl,--gc-sections -Wl,--start-group -lm -lgcc -Wl,--end-group -o "$@"
	$(ARMSIZE) "$@"
