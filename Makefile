CC ?= cc
CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Werror -Wpedantic
SRC = 程序源码
BIN = build
.PHONY: all simulate test firmware clean
all: $(BIN)/servo_sim
$(BIN):
	mkdir -p $@
$(BIN)/servo_sim: $(SRC)/simulation.c $(SRC)/foc.c $(SRC)/node.c $(SRC)/servo.h $(SRC)/feedback.h $(SRC)/plant.h | $(BIN)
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

.PHONY: tune
tune: $(BIN)/servo_sim
	python3 复现工具/速度环整定.py

.PHONY: check-tune
check-tune: tune
	python3 自动测试/复核速度环整定.py "$(BIN)/速度环整定"

.PHONY: simulate-tuned
simulate-tuned: $(BIN)/servo_sim
	mkdir -p "$(BIN)/整定回放"
	./$(BIN)/servo_sim "$(BIN)/整定回放/转速与负载.csv" "$(BIN)/整定回放/CAN总线.csv" --case .0002 .0001 .055 .32 4.5

.PHONY: sil-build sil-test
sil-build:
	$(MAKE) -C 固件/核内试验
sil-test: sil-build
	python3 自动测试/仿真核内闭环.py

.PHONY: feedback-test
feedback-test: $(BIN)/servo_sim
	python3 复现工具/反馈灵敏度.py

.PHONY: recovery-test
$(BIN)/recovery_test: 自动测试/恢复链路.c $(SRC)/recovery.c $(SRC)/recovery.h $(SRC)/node.c $(SRC)/servo.h | $(BIN)
	$(CC) $(CFLAGS) -I$(SRC) 自动测试/恢复链路.c $(SRC)/recovery.c $(SRC)/node.c -o $@
$(BIN)/recovery_edges: 自动测试/恢复判据.c $(SRC)/recovery.c $(SRC)/recovery.h $(SRC)/servo.h | $(BIN)
	$(CC) $(CFLAGS) -I$(SRC) 自动测试/恢复判据.c $(SRC)/recovery.c -o $@
recovery-test: $(BIN)/recovery_test $(BIN)/recovery_edges
	$(BIN)/recovery_edges
	mkdir -p "$(BIN)/失联恢复"
	$(BIN)/recovery_test > "$(BIN)/失联恢复/逐次记录.csv"
	python3 自动测试/复核失联恢复.py "$(BIN)/失联恢复/逐次记录.csv"

.PHONY: recovery-plant-test
$(BIN)/recovery_plant: $(SRC)/recovery_plant.c $(SRC)/slow_gate.c $(SRC)/slow_gate.h $(SRC)/recovery.c $(SRC)/recovery.h $(SRC)/node.c $(SRC)/foc.c $(SRC)/plant.h $(SRC)/servo.h | $(BIN)
	$(CC) $(CFLAGS) -I$(SRC) $(SRC)/recovery_plant.c $(SRC)/slow_gate.c $(SRC)/recovery.c $(SRC)/node.c $(SRC)/foc.c -lm -o $@
$(BIN)/gate_edges: 自动测试/低速判据.c $(SRC)/slow_gate.c $(SRC)/slow_gate.h $(SRC)/recovery.c $(SRC)/recovery.h $(SRC)/servo.h | $(BIN)
	$(CC) $(CFLAGS) -I$(SRC) 自动测试/低速判据.c $(SRC)/slow_gate.c $(SRC)/recovery.c -o $@
recovery-plant-test: $(BIN)/recovery_plant $(BIN)/gate_edges
	$(BIN)/gate_edges
	mkdir -p "$(BIN)/低速再使能"
	$(BIN)/recovery_plant > "$(BIN)/低速再使能/逐次记录.csv"
	python3 自动测试/复核低速恢复.py "$(BIN)/低速再使能/逐次记录.csv" "$(BIN)/低速再使能/结果.csv"
	python3 复现工具/绘制低速再使能.py "$(BIN)/低速再使能/逐次记录.csv" "$(BIN)/低速再使能/轴速对照.svg"

.PHONY: jitter-test
$(BIN)/jitter_trial: $(SRC)/反馈抖动.c $(SRC)/slow_gate.c $(SRC)/slow_gate.h $(SRC)/recovery.c $(SRC)/recovery.h $(SRC)/node.c $(SRC)/foc.c $(SRC)/plant.h $(SRC)/servo.h | $(BIN)
	$(CC) $(CFLAGS) -I$(SRC) $(SRC)/反馈抖动.c $(SRC)/slow_gate.c $(SRC)/recovery.c $(SRC)/node.c $(SRC)/foc.c -lm -o $@
$(BIN)/jitter_edges: 自动测试/抖动判据.c $(SRC)/slow_gate.c $(SRC)/slow_gate.h $(SRC)/recovery.c $(SRC)/recovery.h $(SRC)/servo.h | $(BIN)
	$(CC) $(CFLAGS) -I$(SRC) 自动测试/抖动判据.c $(SRC)/slow_gate.c $(SRC)/recovery.c -o $@
jitter-test: $(BIN)/jitter_trial $(BIN)/jitter_edges
	$(BIN)/jitter_edges
	mkdir -p "$(BIN)/反馈抖动"
	$(BIN)/jitter_trial > "$(BIN)/反馈抖动/逐毫秒.csv"
	python3 自动测试/复核反馈抖动.py "$(BIN)/反馈抖动/逐毫秒.csv"
