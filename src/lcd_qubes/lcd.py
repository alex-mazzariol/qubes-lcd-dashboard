"""Application-specific serial policy without modifying the vendored driver."""

from library.lcd.lcd_comm_rev_a import LcdCommRevA


class DashboardLcd(LcdCommRevA):
    def WriteLine(self, line: bytes) -> None:
        # The upstream driver swallows write timeouts and reconnects on errors
        # (potentially calling os._exit). Let SafeLcdProxy report failures instead.
        # Set this on every write so even a newly opened port has a timeout.
        self.lcd_serial.write_timeout = 1.0
        self.serial_write(line)
