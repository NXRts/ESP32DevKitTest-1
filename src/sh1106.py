"""Driver MicroPython SH1106 I2C untuk layar OLED 1.3 inci 128x64."""

from micropython import const
import framebuf

SET_DISP = const(0xAE)
SET_DISP_CLK_DIV = const(0xD5)
SET_MUX_RATIO = const(0xA8)
SET_DISP_OFFSET = const(0xD3)
SET_DISP_START_LINE = const(0x40)
SET_CHARGE_PUMP = const(0xAD)
SET_SEG_REMAP = const(0xA1)
SET_COM_OUT_DIR = const(0xC8)
SET_COM_PIN_CFG = const(0xDA)
SET_CONTRAST = const(0x81)
SET_PRECHARGE = const(0xD9)
SET_VCOM_DESEL = const(0xDB)
SET_ENTIRE_ON = const(0xA4)
SET_NORM_INV = const(0xA6)


class SH1106_I2C(framebuf.FrameBuffer):
    """Driver OLED SH1106 via I2C (dengan offset kolom 2 piksel)."""

    def __init__(self, width, height, i2c, addr=0x3C, col_offset=2):
        self.width = width
        self.height = height
        self.i2c = i2c
        self.addr = addr
        self.col_offset = col_offset
        self.pages = self.height // 8
        self.buffer = bytearray(self.pages * self.width)
        self.mv = memoryview(self.buffer)
        self.temp = bytearray(2)
        self.write_list = [b"\x40", None]
        super().__init__(self.buffer, self.width, self.height, framebuf.MONO_VLSB)
        self.init_display()

    def write_cmd(self, cmd):
        self.temp[0] = 0x80
        self.temp[1] = cmd
        self.i2c.writeto(self.addr, self.temp)

    def write_data(self, buf):
        self.write_list[1] = buf
        self.i2c.writevto(self.addr, self.write_list)

    def init_display(self):
        for cmd in (
            SET_DISP | 0x00,
            SET_DISP_CLK_DIV,
            0x80,
            SET_MUX_RATIO,
            self.height - 1,
            SET_DISP_OFFSET,
            0x00,
            SET_DISP_START_LINE | 0x00,
            SET_CHARGE_PUMP,
            0x8B,
            SET_SEG_REMAP,
            SET_COM_OUT_DIR,
            SET_COM_PIN_CFG,
            0x12,
            SET_CONTRAST,
            0xFF,
            SET_PRECHARGE,
            0x1F,
            SET_VCOM_DESEL,
            0x40,
            SET_ENTIRE_ON,
            SET_NORM_INV,
            SET_DISP | 0x01,
        ):
            self.write_cmd(cmd)
        self.fill(0)
        self.show()

    def poweroff(self):
        self.write_cmd(SET_DISP | 0x00)

    def poweron(self):
        self.write_cmd(SET_DISP | 0x01)

    def contrast(self, contrast):
        self.write_cmd(SET_CONTRAST)
        self.write_cmd(contrast)

    def invert(self, invert):
        self.write_cmd(SET_NORM_INV | (invert & 1))

    def show(self):
        low_col = self.col_offset & 0x0F
        high_col = 0x10 | ((self.col_offset >> 4) & 0x0F)
        for page in range(self.pages):
            self.write_cmd(0xB0 | page)
            self.write_cmd(low_col)
            self.write_cmd(high_col)
            start = page * self.width
            self.write_data(self.mv[start : start + self.width])
