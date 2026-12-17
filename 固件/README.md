# STM32 通信监视器

目标为 B-G431B-ESC1（STM32G431CBU6）。这个固件只实现总线监视节点，没有电机电流/角度采样中断，也不启用 TIM1 或功率级，不能使电机转动。主机中的 FOC 控制算法与电机模型由根目录 `make test` 测试；目标代码与主机共享的是状态机、SDO/PDO 和心跳实现。尚未烧录、上电或在真实 CAN 总线上测试。

## 构建

Linux 上安装 GNU Make、Arm GNU 工具链（`gcc-arm-none-eabi` 和 `binutils-arm-none-eabi`），从项目根目录运行：

```sh
make firmware
arm-none-eabi-size build/固件/通信监视器.elf
arm-none-eabi-readelf -h build/固件/通信监视器.elf
```

参考构建采用 GCC 14.2.1、binutils 2.44，目标 Cortex-M4 Thumb，入口位于 0x08000000 的 Flash 映像。链接脚本仅用 16 KiB SRAM。没有依赖厂商 HAL、外部 CANopen 栈或 C 标准库。生成的 BIN 与[参考副本](参考构建/通信监视器.bin)可以在同版本工具链下比对。

## 能核对什么

- 冷复位以 16 MHz HSI 工作，FDCAN1 从 PCLK1 取时钟。以 2 分频、每位 16 个时间量子设置 500 kbit/s；采样点 87.5%，SJW 为 2 个时间量子。检查到的时钟树不符时，程序不启动通信。没有实测位时序或振荡器误差。
- CAN_RX 为 PA11，CAN_TX 为 PB9。PC11 置低，PC14 置低（不启用板载终端）；终端位置与台架接线见硬件资料。默认不配置三相 PWM 引脚或 TIM1。
- 上电启动帧、心跳、按同步帧发送的状态、加急 SDO 的处理与主机共用代码。实机目标把驱动许可信号固定为 0。总线关闭时停在故障状态，不自动重启。
- 此版本不提供功率母线上电步骤。参考程序的时序和针脚来自 [ST UM2516，表 4](https://www.st.com/resource/en/user_manual/dm00564746-electronic-speed-controller-discovery-kit-for-drones-with-stm32g431cb-stmicroelectronics.pdf)、[ST RM0440，RCC 与 FDCAN 章节](https://www.st.com/resource/en/reference_manual/dm00355726-stm32g4-series-advanced-armbased-32bit-mcus-stmicroelectronics.pdf)。
