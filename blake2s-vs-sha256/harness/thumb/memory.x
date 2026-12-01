/* QEMU mps2-an505 (Cortex-M33), secure aliases: SSRAM1 code at 0x10000000, SSRAM2 data at 0x38000000.
   The benchmark selector is written by QEMU's loader device at 0x38100000, outside RAM below. */
MEMORY
{
  FLASH : ORIGIN = 0x10000000, LENGTH = 4M
  RAM   : ORIGIN = 0x38000000, LENGTH = 1M
}
