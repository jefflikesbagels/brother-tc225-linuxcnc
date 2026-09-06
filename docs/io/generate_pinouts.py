#!/usr/bin/env python3
"""Generate terminal-level Mesa pinout CSVs from reviewed manual tables."""

import csv
from pathlib import Path

ROOT = Path(__file__).parent
PINOUT = ROOT / "board-pinouts"
MACHINE = ROOT / "machine"
HEADER = ["board", "connector", "pin", "board_signal", "direction",
          "electrical_type", "logical_channel", "hal_pin_template",
          "machine_function", "wire_label", "verified", "notes", "manual_page"]


def write(name, rows, header=HEADER):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([header, *rows])


def row(board, conn, pin, signal, direction="", electrical="", channel="",
        hal="", notes="", page=""):
    return [board, conn, pin, signal, direction, electrical, channel, hal,
            "", "", "false", notes, page]


def indexed_rows(board, conn, inputs, outputs, page, host_channel=None):
    rows = []
    for pin, number in inputs:
        signal = f"INPUT{number}"
        hal = ""
        if host_channel is not None:
            hal = (f"hm2_7i76e.0.{board.lower()}.0.{host_channel}."
                   f"input-{number:02d}")
        rows.append(row(board, conn, pin, signal, "input", "isolated field input",
                        f"input-{number:02d}", hal,
                        "Expected HAL template; verify by live enumeration", page))
    for pin, number in outputs:
        signal = f"OUTPUT{number}"
        hal = ""
        if host_channel is not None:
            hal = (f"hm2_7i76e.0.{board.lower()}.0.{host_channel}."
                   f"output-{number:02d}")
        rows.append(row(board, conn, pin, signal, "output", "sourcing field output",
                        f"output-{number:02d}", hal,
                        "Expected HAL template; verify by live enumeration", page))
    return sorted(rows, key=lambda r: int(r[2]))


def make_7i85():
    rows = []
    tb3 = ["QA0", "/QA0", "GND", "QB0", "/QB0", "+5V", "IDX0", "/IDX0",
           "QA1", "/QA1", "GND", "QB1", "/QB1", "+5V", "IDX1", "/IDX1",
           "QA2", "/QA2", "GND", "QB2", "/QB2", "+5V", "IDX2", "/IDX2"]
    tb2 = ["QA3", "/QA3", "GND", "QB3", "/QB3", "+5V", "IDX3", "/IDX3",
           "GND", "GND", "RX0", "/RX0", "TX0", "/TX0", "+5V", "+5V",
           "GND", "GND", "RX1", "/RX1", "TX1", "/TX1", "+5V", "+5V"]
    tb1 = ["GND", "GND", "RX2", "/RX2", "TX2", "/TX2", "+5V", "+5V",
           "GND", "GND", "RX3", "/RX3", "TX3", "/TX3", "+5V", "+5V",
           "GND", "GND", "RX4", "/RX4", "TX4", "/TX4", "+5V", "+5V"]
    for conn, signals, page in (("TB3", tb3, "6"), ("TB2", tb2, "7"), ("TB1", tb1, "8")):
        for pin, signal in enumerate(signals, 1):
            power = signal in ("GND", "+5V")
            direction = "power" if power else "output" if "TX" in signal else "input"
            electrical = "5 V" if power else "RS-422 / TTL selectable" if conn != "TB1" and any(x in signal for x in ("QA", "QB", "IDX")) else "RS-422"
            digits = "".join(c for c in signal if c.isdigit())
            channel = (f"encoder-{digits}" if any(x in signal for x in ("QA", "QB", "IDX"))
                       else f"serial-{digits}" if any(x in signal for x in ("RX", "TX")) else "")
            note = ""
            if conn == "TB1" and digits in ("2", "3", "4"):
                note = {"2": "7I84U; HostMot2 channel 4", "3": "7I84; HostMot2 channel 5",
                        "4": "7I73; HostMot2 channel 6"}[digits]
            rows.append(row("7I85", conn, pin, signal, direction, electrical, channel,
                            notes=note, page=page))
    host = {1:"RX4",14:"TX4",2:"RX3",15:"TX3",3:"RX2",16:"TX2",4:"RX1",
            17:"TX1",5:"RX0",6:"TX0",7:"ENCMUX",8:"MENCA0",9:"MENCB0",
            10:"MIDX0",11:"MENCA1",12:"MENCB1",13:"MIDX1",18:"GND",19:"GND",
            20:"GND",21:"GND",22:"GND / 5V",23:"GND / 5V",24:"GND / 5V",25:"GND / 5V"}
    for pin in range(1, 26):
        signal = host[pin]
        rows.append(row("7I85", "P1-DB25-HOST", pin, signal,
                        "power" if "GND" in signal or "5V" in signal else "bidirectional",
                        "FPGA daughtercard interface", notes="Connects to 7I76EU P1", page="4"))
    rows += [row("7I85", "P1-POWER", 1, "GND", "power", "5 V common", page="5"),
             row("7I85", "P1-POWER", 2, "+5V", "power", "5 VDC", page="5")]
    write("board-pinouts/7i85-pinout.csv", rows)


def make_7i84(board, host_channel):
    rows = indexed_rows(board, "TB3", [(p, p - 1) for p in range(1, 17)],
                        [(p, p - 17) for p in range(17, 25)], "4", host_channel)
    rows += indexed_rows(board, "TB2", [(p, p + 15) for p in range(1, 17)],
                         [(p, p - 9) for p in range(17, 25)], "5", host_channel)
    for pin, signal in enumerate(["RXA", "RXB", "TXA", "GND", "GND", "TXB", "+5V", "+5V"], 1):
        direction = "power" if signal in ("GND", "+5V") else "input" if signal.startswith("RX") else "output"
        rows.append(row(board, "J1", pin, signal, direction, "RS-422 / 5 V power",
                        "smart-serial", page="6"))
    for pin, signal in enumerate(["VFIELDB", "VFIELDB", "VFIELDA", "VFIELDA", "VIN", "GROUND", "GROUND", "GROUND"], 1):
        rows.append(row(board, "TB1", pin, signal, "power", "field/logic power", page="7"))
    write(f"board-pinouts/{board.lower()}-pinout.csv", rows)


def make_7i73():
    rows = []
    # Hardware mode for this machine: no keypad and no LCD
    # (W5=DOWN, W6=DOWN, W7=DOWN).  In this mode P1's former keypad/LCD
    # pins become ordinary I/O.  The signal names below follow the manual's
    # no-keypad/no-LCD option table (manual page 6).
    p1 = ["GND", "GND", "OUTPUT10", "OUTPUT11", "OUTPUT12", "OUTPUT13",
          "OUTPUT14", "OUTPUT15", "OUTPUT16", "OUTPUT17", "INPUT16",
          "INPUT17", "INPUT18", "INPUT19", "INPUT20", "INPUT21", "INPUT22",
          "INPUT23", "GND", "RES", "RES", "RES", "RES", "GND", "+5V",
          "RES", "GND", "+5V", "OUTPUT21", "OUTPUT20", "OUTPUT19",
          "OUTPUT18", "OUTPUT2", "OUTPUT3", "OUTPUT4", "OUTPUT5",
          "OUTPUT6", "OUTPUT7", "OUTPUT8", "OUTPUT9"]
    for pin, signal in enumerate(p1, 1):
        direction = ("reserved" if signal == "RES" else
                     "power" if signal in ("GND", "+5V") else
                     "input" if signal.startswith("INPUT") else "output")
        channel = (f"input-{int(signal[5:]):02d}" if signal.startswith("INPUT") else
                   f"output-{int(signal[6:]):02d}" if signal.startswith("OUTPUT") else "")
        electrical = ("5 V / common" if direction == "power" else
                      "reserved" if direction == "reserved" else
                      "MPG pendant I/O")
        notes = "No keypad/LCD mode: W5=DOWN, W6=DOWN, W7=DOWN."
        if signal.startswith("INPUT"):
            notes += " Former KEY8-KEY15 pin; 10K pull-up per manual."
        elif signal.startswith("OUTPUT"):
            notes += " Former keypad/LCD pin reassigned as a general output."
            if signal == "OUTPUT21":
                notes += " LCD11-derived output has the manual's 1 mS RC filter and 1K series resistance."
        rows.append(row("7I73", "P1", pin, signal, direction, electrical,
                        channel, notes=notes, page="5"))
    p2 = ["GND", "GND", "IN0", "IN1", "IN2", "IN3", "IN4", "IN5", "IN6", "IN7",
          "AVDD", "AVDD", "GND", "IN8", "IN9", "IN10", "IN11", "IN12", "IN13",
          "IN14", "IN15", "GND", "OUT0", "GND", "OUT1", "GND", "/COMM", "/FAULT",
          "3.3V", "GND", "OD0", "+5V", "OD1", "+5V"]
    for pin, signal in enumerate(p2, 1):
        direction = "input" if signal.startswith("IN") else "power" if signal in ("GND", "AVDD", "3.3V", "+5V") else "output"
        channel = ""
        notes = ""
        if signal.startswith("IN"):
            number = int(signal[2:])
            channel = f"input-{number:02d}"
            notes = "Digital pendant input."
            if number < 8:
                notes += " Also analog-capable in supported software modes."
            else:
                notes += " 5 V tolerant and available for MPG encoder inputs."
            if number == 8:
                signal = "MPG0_A"
                channel = "encoder-0-a"
                notes = "Single-MPG setup: encoder 0 A phase; also readable as input-08."
            elif number == 9:
                signal = "MPG0_B"
                channel = "encoder-0-b"
                notes = "Single-MPG setup: encoder 0 B phase; also readable as input-09."
            elif number >= 10:
                notes += " Unused by the single-MPG setup; available for additional encoder channels."
        elif signal in ("OUT0", "OUT1"):
            channel = f"output-{int(signal[3:]):02d}"
            notes = "Pendant output."
        elif signal in ("OD0", "OD1"):
            notes = "Open-drain pendant output."
        elif signal in ("/COMM", "/FAULT"):
            notes = "7I73 communication/status output."
        rows.append(row("7I73", "P2", pin, signal, direction, "MPG pendant I/O",
                        channel, notes=notes, page="7"))
    for pin, signal in enumerate(["RX-", "RX+", "TX-", "GND", "GND", "TX+", "+5V", "+5V"], 1):
        direction = "power" if signal in ("GND", "+5V") else "input" if signal.startswith("RX") else "output"
        rows.append(row("7I73", "J1", pin, signal, direction, "RS-422 / 5 V power",
                        "smart-serial", notes="7I85 serial 4; HostMot2 channel 6. Set W10/W11 UP when this is the serial endpoint.", page="8"))
    write("board-pinouts/7i73-pinout.csv", rows)


def make_7i76eu():
    rows = []
    for pin, signal in enumerate(["VFIELD"] * 4 + ["VIN"] + ["GROUND"] * 3, 1):
        rows.append(row("7I76EU", "TB1", pin, signal, "power", "5-28 V field/logic power", page="13"))
    tb2 = ["GND", "STEP0-", "STEP0+", "DIR0-", "DIR0+", "+5VP", "GND", "STEP1-", "STEP1+", "DIR1-", "DIR1+", "+5VP", "GND", "STEP2-", "STEP2+", "DIR2-", "DIR2+", "+5VP", "GND", "STEP3-", "STEP3+", "DIR3-", "DIR3+", "+5VP"]
    for pin, signal in enumerate(tb2, 1):
        rows.append(row("7I76EU", "TB2", pin, signal, "power" if signal in ("GND", "+5VP") else "output", "differential step/dir or 5 V", page="8"))
    tb3 = ["GND", "STEP4-", "STEP4+", "DIR4-", "DIR4+", "+5VP", "ENCA+", "ENCA-", "GND", "ENCB+", "ENCB-", "+5VP", "IDX+", "IDX-", "GND", "RS-422 RX+", "RS-422 RX-", "RS-422 TX+", "RS-422 TX-", "+5VP", "UNREG LOGIC PWR+ IN", "UNREG LOGIC PWR+ IN", "GND", "GND"]
    for pin, signal in enumerate(tb3, 1):
        direction = "power" if signal in ("GND", "+5VP", "UNREG LOGIC PWR+ IN") else "output" if "STEP" in signal or "DIR" in signal or "TX" in signal else "input"
        rows.append(row("7I76EU", "TB3", pin, signal, direction, "step/dir, encoder, RS-422, or power", page="9"))
    for pin, signal in enumerate(["SPINDLE-", "SPINDLE OUT", "SPINDLE+", "NC", "SPINDLE ENA- / FWD-", "SPINDLE ENA+ / FWD+", "SPINDLE DIR- / REV-", "SPINDLE DIR+ / REV+"], 1):
        rows.append(row("7I76EU", "TB4", pin, signal, "not-connected" if signal == "NC" else "output", "isolated spindle interface", page="10"))
    rows += indexed_rows("7I76EU", "TB6", [(p, p - 1) for p in range(1, 17)], [(p, p - 17) for p in range(17, 25)], "11")
    rows += indexed_rows("7I76EU", "TB5", [(p, p + 15) for p in range(1, 17)], [(p, p - 9) for p in range(17, 25)], "12")
    for r in rows:
        if r[0] == "7I76EU" and r[1] in ("TB5", "TB6"):
            number = int("".join(c for c in r[3] if c.isdigit()))
            io = "input" if r[3].startswith("INPUT") else "output"
            r[7] = f"hm2_7i76e.0.7i76.0.0.{io}-{number:02d}"
            r[11] = ""
    rows += [row("7I76EU", "P4", 1, "+5V", "power", "5 VDC", page="6"),
             row("7I76EU", "P4", 2, "GND", "power", "logic common", page="6"),
             row("7I76EU", "FRAME-GROUND", 1, "FRAME GROUND", "power", "protective earth", page="6")]
    p1 = {1:"IO17",2:"IO18",3:"IO19",4:"IO20",5:"IO21",6:"IO22",7:"IO23",
          8:"IO24",9:"IO25",10:"GND",11:"IO26",12:"GND",13:"IO27",14:"GND",
          15:"IO28",16:"GND",17:"IO29",18:"GND / 5V",19:"IO30",20:"GND / 5V",
          21:"IO31",22:"GND / 5V",23:"IO32",24:"GND / 5V",25:"IO33",26:"GND / 5V"}
    p3 = {1:"IO34",2:"IO35",3:"IO36",4:"IO37",5:"IO38",6:"IO39",7:"IO40",
          8:"IO41",9:"IO42",10:"GND",11:"IO43",12:"GND",13:"IO44",14:"GND",
          15:"IO45",16:"GND",17:"IO46",18:"GND / 5V",19:"IO47",20:"GND / 5V",
          21:"IO48",22:"GND or 5V",23:"IO49",24:"GND or 5V",25:"IO50",26:"GND or 5V"}
    for connector, signals in (("P1", p1), ("P3", p3)):
        for pin, signal in signals.items():
            note = "Connects to 7I85 host DB25 through adapter/cable" if connector == "P1" else ""
            rows.append(row("7I76EU", connector, pin, signal,
                            "power" if "GND" in signal or "5V" in signal else "bidirectional",
                            "FPGA expansion I/O", notes=note, page="7"))
    write("board-pinouts/7i76eu-pinout.csv", rows)


if __name__ == "__main__":
    make_7i76eu()
    make_7i85()
    make_7i84("7I84", 5)
    make_7i84("7I84U", 4)
    make_7i73()
