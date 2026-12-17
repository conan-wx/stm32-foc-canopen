CROSS ?= arm-none-eabi-
CC = $(CROSS)gcc
OBJCOPY = $(CROSS)objcopy
SIZE = $(CROSS)size
DIR = ../build/固件
FLAGS = -std=c11 -mcpu=cortex-m4 -mthumb -Os -ffreestanding -fno-builtin -ffunction-sections -fdata-sections -Wall -Wextra -Werror
.PHONY: all
all: $(DIR)/通信监视器.bin
$(DIR):
	mkdir -p "$@"
$(DIR)/通信监视器.elf: startup.c board.c ../程序源码/node.c ../程序源码/servo.h g431.ld | $(DIR)
	$(CC) $(FLAGS) -nostdlib -Tg431.ld startup.c board.c ../程序源码/node.c -Wl,--gc-sections,-Map,$(DIR)/通信监视器.map -lgcc -o "$@"
	$(SIZE) "$@"
$(DIR)/通信监视器.bin: $(DIR)/通信监视器.elf
	$(OBJCOPY) -O binary "$<" "$@"
