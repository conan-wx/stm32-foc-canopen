CC ?= cc
CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Werror -Wpedantic
SRC = 程序源码
BIN = build
.PHONY: all simulate test firmware clean
all: $(BIN)/servo_sim
$(BIN):
	mkdir -p $@
$(BIN)/servo_sim: $(SRC)/simulation.c $(SRC)/foc.c $(SRC)/node.c $(SRC)/servo.h | $(BIN)
	$(CC) $(CFLAGS) $(SRC)/simulation.c $(SRC)/foc.c $(SRC)/node.c -lm -o $@
simulate: $(BIN)/servo_sim
	mkdir -p "$(BIN)/输出"
	./$(BIN)/servo_sim "$(BIN)/输出/转速与负载.csv" "$(BIN)/输出/CAN总线.csv"
	./$(BIN)/servo_sim "$(BIN)/输出/失联轨迹.csv" "$(BIN)/输出/失联总线.csv" timeout
$(BIN)/servo_test: 自动测试/test_servo.c $(SRC)/foc.c $(SRC)/node.c $(SRC)/servo.h | $(BIN)
	$(CC) $(CFLAGS) -I$(SRC) 自动测试/test_servo.c $(SRC)/foc.c $(SRC)/node.c -lm -o $@
test: $(BIN)/servo_test simulate
	./$(BIN)/servo_test
	python3 自动测试/验收轨迹.py "$(BIN)/输出"
firmware:
	$(MAKE) -C 固件
clean:
	$(RM) -r $(BIN)
