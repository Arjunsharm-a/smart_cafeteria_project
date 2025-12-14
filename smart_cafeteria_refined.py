# smart_cafeteria_refined.py
# Simple Smart Cafeteria FSM simulation (paise units; 100 paise = ₹1)

import csv
import time
from dataclasses import dataclass, field
from typing import Dict, Optional, List

TICK_MS = 50  # simulation tick in ms

@dataclass
class SaleEvent:
    tick: int
    action: str
    item: Optional[str]
    price_charged: int
    change_returned: int
    credit_before: int

@dataclass
class Cafeteria:
    price: Dict[str,int]                # paise
    stock: Dict[str,int]
    credit: int = 0
    selected: Optional[str] = None
    state: str = "IDLE"
    promo_mode: str = "global"          # "off", "global", "per_item"
    promo_N_global: int = 0
    promo_counter_global: int = 0
    promo_N_item: Dict[str,int] = field(default_factory=dict)
    promo_counter_item: Dict[str,int] = field(default_factory=dict)
    dispense_ms: int = 1000
    dispense_timer: int = 0
    sales_log: List[SaleEvent] = field(default_factory=list)
    tick_count: int = 0

    def pulse_tick(self):
        """Call each TICK_MS to advance timers."""
        self.tick_count += 1
        if self.state == "DISPENSE":
            if self.dispense_timer > 0:
                self.dispense_timer -= TICK_MS
            if self.dispense_timer <= 0:
                self._on_dispense_done()

    def coin(self, v:int):
        """
        Add coin (paise). If we were in SELECTED and now have enough credit,
        immediately start dispensing (Mealy behaviour).
        """
        before = self.credit
        self.credit += v
        # If we were idle, move to HAS_CREDIT
        if self.state == "IDLE":
            self.state = "HAS_CREDIT"

        self._display(f"Coin +₹{v/100:.2f} -> Credit ₹{self.credit/100:.2f}")

        # If user had already selected an item and now credit is enough, start dispense
        if self.state == "SELECTED" and self.selected is not None:
            # re-evaluate effective price (promo may apply)
            eff_price = self._effective_price(self.selected)
            if self.credit >= eff_price:
                self._start_dispense(self.selected, eff_price)

        return before


    def pay(self, v:int):
        return self.coin(v)

    def select(self, item:str):
        if item not in self.price:
            self._display("Invalid item")
            return
        self.selected = item
        if self.stock.get(item,0) <= 0:
            self._display("OUT OF STOCK")
            return
        eff_price = self._effective_price(item)
        if self.credit >= eff_price:
            self._start_dispense(item, eff_price)
        else:
            self.state = "SELECTED"
            need = eff_price - self.credit
            self._display(f"Need ₹{need/100:.2f} more for {item}")

    def cancel(self):
        if self.credit > 0:
            amt = self.credit
            self.credit = 0
            self.state = "IDLE"
            self._display(f"Refunded ₹{amt/100:.2f}")
            self._log_event("CANCEL", None, 0, amt, amt)
        else:
            self._display("Nothing to refund")

    def admin_refill(self, item:str, qty:int):
        self.stock[item] = self.stock.get(item,0) + qty
        self._display(f"Refilled {item} by {qty}")

    def _effective_price(self, item):
        if self.promo_mode == "per_item":
            N = self.promo_N_item.get(item, 0)
            if N>0 and ((self.promo_counter_item.get(item,0)+1) % N == 0):
                return 0
        if self.promo_mode == "global" and self.promo_N_global>0:
            if ((self.promo_counter_global+1) % self.promo_N_global) == 0:
                return 0
        return self.price[item]

    def _start_dispense(self, item, price_charged):
        credit_before = self.credit
        change = max(0, self.credit - price_charged)
        self.stock[item] -= 1
        if self.promo_mode == "global" and self.promo_N_global>0:
            self.promo_counter_global += 1
        if self.promo_mode == "per_item":
            self.promo_counter_item[item] = self.promo_counter_item.get(item,0) + 1

        self.state = "DISPENSE"
        self.dispense_timer = self.dispense_ms
        self.credit -= price_charged
        self._display(f"Dispensing {item} (Charge ₹{price_charged/100:.2f})")
        self._log_event("DISPENSE_START", item, price_charged, change, credit_before)

    def _on_dispense_done(self):
        change = 0
        if self.credit > 0:
            change = self.credit
            self._display(f"Returning change ₹{change/100:.2f}")
            self._log_event("CHANGE_RETURN", None, 0, change, 0)
            self.credit = 0
        else:
            self._display("No change")

        self.state = "IDLE"
        self.selected = None
        self._log_event("DISPENSE_DONE", None, 0, 0, 0)

    def _display(self, msg:str):
        print(f"[DISPLAY] {msg}")

    def _log_event(self, action, item, price_charged, change_returned, credit_before):
        ev = SaleEvent(tick=self.tick_count, action=action, item=item,
                       price_charged=price_charged, change_returned=change_returned,
                       credit_before=credit_before)
        self.sales_log.append(ev)

    def dump_csv(self, fn="cafeteria_trace.csv"):
        with open(fn, "w", newline='') as f:
            w = csv.writer(f)
            w.writerow(["tick","action","item","price_charged","change_returned","credit_before"])
            for e in self.sales_log:
                w.writerow([e.tick,e.action,e.item or "",e.price_charged,e.change_returned,e.credit_before])

if __name__ == "__main__":
    menu_price = {"Tea":2000, "Sandwich":5000, "Rice":8000}
    stock = {"Tea":3, "Sandwich":2, "Rice":1}
    caf = Cafeteria(price=menu_price, stock=stock,
                    promo_mode="global", promo_N_global=5, dispense_ms=500)

    caf.coin(2000)
    caf.select("Tea")

    for _ in range(15):
        caf.pulse_tick()
        time.sleep(TICK_MS/1000.0)

    caf.coin(5000)
    caf.select("Rice")
    caf.coin(3000)

    for _ in range(30):
        caf.pulse_tick()
        time.sleep(TICK_MS/1000.0)

    caf.dump_csv()
    print("Trace saved to cafeteria_trace.csv")