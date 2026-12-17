import csv,json,struct,subprocess
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import (Uc,UcError,UC_ARCH_ARM,UC_MODE_THUMB,UC_MODE_MCLASS,
                     UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC)
from unicorn.arm_const import (UC_CPU_ARM_CORTEX_M4, UC_ARM_REG_PC, UC_ARM_REG_SP)

ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'build/核内试验'
FLASH=0x08000000
FLASH_SIZE=128*1024
SRAM=0x20000000
SRAM_SIZE=16*1024
N=321
MAX_INSTRUCTIONS=1_200_000_000
PRERUN_FILL=0xA5
FIELDS='time_ms target_rpm speed_mrpm id_mA iq_mA iq_ref_mA duty_u_ppm duty_v_ppm duty_w_ppm statusword'.split()
SIZE=24+N*len(FIELDS)*4

def reject(message):
    raise RuntimeError(message)

def run_arm():
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M4)
    u.mem_map(FLASH,FLASH_SIZE,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    u.mem_map(SRAM,SRAM_SIZE,UC_PROT_READ|UC_PROT_WRITE)
    u.mem_write(SRAM,bytes([PRERUN_FILL])*SRAM_SIZE)
    with (B/'闭环核内试验.elf').open('rb') as f:
        e=ELFFile(f)
        if e['e_machine']!='EM_ARM' or e.elfclass!=32 or not e.little_endian:
            reject('需要 32 位小端 ARM ELF')
        for p in e.iter_segments():
            if p['p_type']!='PT_LOAD' or not p['p_filesz']: continue
            dest=p['p_paddr']
            if not FLASH<=dest<=FLASH+FLASH_SIZE-p['p_filesz']:
                reject('有文件段越出 Flash 地址窗口')
            u.mem_write(dest,p.data())
        syms=e.get_section_by_name('.symtab')
        def symbol(key):
            return syms.get_symbol_by_name(key)[0]
        entry=int(e['e_entry'])
        finish=int(symbol('sil_done')['st_value'])&~1
        capture=symbol('sil_result')
        cap_start=int(capture['st_value'])
        bss_end=int(symbol('_ebss')['st_value'])
    initial_sp,vector_entry=struct.unpack('<II',u.mem_read(FLASH,8))
    if initial_sp!=SRAM+SRAM_SIZE or vector_entry!=entry or not entry&1:
        reject('入口地址或初始栈指针不符')
    if cap_start<SRAM or cap_start+SIZE>bss_end or int(capture['st_size'])!=SIZE:
        reject('ELF 的遥测布局不符')
    u.mem_protect(FLASH,FLASH_SIZE,UC_PROT_READ|UC_PROT_EXEC)
    # No GPIO, timer, ADC, FDCAN or debug MMIO is mapped.
    u.reg_write(UC_ARM_REG_SP,initial_sp)
    try:
        u.emu_start(vector_entry,finish,count=MAX_INSTRUCTIONS)
    except UcError as e:
        reject(f'仿真核停止于 0x{u.reg_read(UC_ARM_REG_PC):08x}: {e}')
    if u.reg_read(UC_ARM_REG_PC)!=finish:
        reject(f'没有到达结束标记；PC=0x{u.reg_read(UC_ARM_REG_PC):08x} 结束=0x{finish:08x} SRAM={u.mem_read(cap_start,24).hex()} 指令上限 {MAX_INSTRUCTIONS}')
    gap=bytes(u.mem_read(bss_end,initial_sp-bss_end))
    changed=next((i for i,x in enumerate(gap) if x!=PRERUN_FILL),len(gap))
    return bytes(u.mem_read(cap_start,SIZE)),dict(elf_text_entry=f'0x{entry:08x}',sram_bytes=SRAM_SIZE,
            minimum_untouched_gap_bytes=changed,mmio_mapped=False)

def decode(data):
    if len(data)!=SIZE: reject('遥测字节数不符')
    magic,count,bad,fault,reason,last=struct.unpack_from('<6I',data)
    if magic!=0x53494C33 or count!=N or bad or fault!=1041000 or reason!=0x8130 or last!=940000:
        reject(f'遥测头校验失败：{(hex(magic),count,bad,fault,hex(reason),last)}')
    rows=list(struct.iter_unpack('<10i',data[24:]))
    if any(r[0]!=i*4 for i,r in enumerate(rows)):
        reject('遥测时间轴不符')
    return rows,{'last_rpdo_us':last,'fault_us':fault,'fault_code':f'0x{reason:04x}'}

def check_scenario(rows):
    find=lambda ms:rows[ms//4]
    if find(0)[-1]!=0x40 or find(32)[-1]!=0x27:
        reject('状态机没有按预期使能')
    if not 290000<find(400)[2]<305000 or not find(452)[2]<find(448)[2] or not -230000<find(928)[2]<-195000:
        reject('未观测到正转、负载跌速或反转')
    for row in rows:
        if row[0]>=1044 and not (row[1]==row[5]==0 and row[6:9]==(500000,)*3 and row[-1]==0x08):
            reject('故障后的虚拟逆变器未回到中位占空比或给定未清零')

def main():
    arm,info=run_arm()
    host=subprocess.check_output([str(B/'host_eval')])
    A,arc=decode(arm);H,_=decode(host)
    check_scenario(A); check_scenario(H)
    err={name:max(abs(a[i]-h[i]) for a,h in zip(A,H)) for i,name in enumerate(FIELDS)}
    tol=(0,0,1,1,1,1,2,2,2,0)
    if any(err[k]>x for k,x in zip(FIELDS,tol)):
        reject(f'本机和 ARM 邻差超出容许值：{err}')
    with (B/'闭环回放.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(FIELDS);w.writerows(A)
    brief=dict(cpu='Cortex-M4',modes='Thumb/M-class, software float',simulation_cycles=25601,
            telemetry_samples=N,telemetry_period_ms=4,verified_sample_limits=list(tol),
            max_difference=err,records_byte_identical=arm==host,**arc,**info)
    (B/'核内复核.json').write_text(json.dumps(brief,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(brief,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
