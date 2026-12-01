# Rack Server SR-500 Hardware Guide

## Fan modules

The SR-500 has six hot-swappable fan modules at the front of the chassis, numbered 1 to 6 from left to right. The baseboard management controller (BMC) monitors each fan speed. A fan failure alarm appears on the front-panel LED, in the BMC web interface and in the system event log.

Most fan alarms after maintenance are not failed fans. When the top cover is removed, fan modules are often pulled partly out of their connectors and not pushed back fully. The fan still spins from residual contact but the tachometer signal is lost, so the BMC reports a failure.

Procedure for a fan failure alarm:

1. Open the BMC event log and note which fan module number reports the fault.
2. Press the release tab on that module and pull it out completely.
3. Check the connector pins for damage or debris.
4. Push the module back firmly until the latch clicks. You should feel two stages of resistance.
5. Wait 30 seconds and check that the fan speed reading returns in the BMC sensor page.
6. Clear the alarm from the BMC event log.

If the alarm returns after reseating, swap the module into a different slot. If the fault follows the module, replace the fan module (part SR5-FAN-60). If the fault stays with the slot, the fan board connector is damaged and the fan board needs replacement.

Never run the server with a fan slot empty for more than 60 seconds. The remaining fans cannot maintain pressure and the processors throttle within minutes.

## Thermal management

The SR-500 is designed for front-to-back airflow with an inlet temperature between 10 C and 27 C. Above 27 C the fans ramp to full speed. Above 35 C inlet temperature, the processors throttle and the BMC logs an overtemperature warning.

Common causes of overtemperature warnings in the field:

Missing blanking panels. Empty drive bays, empty PCIe slots and empty rack units let hot exhaust air recirculate to the front. Install blanking panels in every empty drive bay and in every empty rack unit above and below the server.

Cables blocking the intake. Bundles of network cables tied across the front bezel restrict airflow. Route cables to the side and keep the front intake clear.

Hot aisle mixing. If the rack has no doors or the aisle containment is broken, hot air from the back of the rack returns to the front. Measure the inlet temperature at the front bezel with a probe rather than relying on the room thermostat.

Dust filters. Optional front bezel filters must be cleaned every three months. A clogged filter has the same effect as a failed fan.

Thermal paste. Only after the steps above, and only if one processor runs more than 10 C hotter than the other under the same load, remove the heatsink and replace the thermal compound.

## Power supplies

The SR-500 ships with two redundant 800 W hot-swappable power supply units (PSUs). When one PSU stops supplying power, the server keeps running but the BMC raises a power supply redundancy lost alert and the PSU status LED turns amber.

Steps for a redundancy lost alert:

1. Check that both power cords are fully seated in the PSUs and in the power distribution unit (PDU). Cords are often disturbed during work in a crowded rack.
2. Confirm the PDU outlet is live with a known good device. Check the PDU breaker.
3. Make sure the two PSUs are connected to different PDUs on different circuits. Two PSUs on the same PDU give no real redundancy.
4. If the cord and outlet are good and the LED stays amber, pull the PSU by its handle and reinsert it firmly.
5. If the fault persists, replace the PSU (part SR5-PSU-800). The PSU is hot-swappable; the server can stay running while the other PSU carries the load.

Never mix PSUs of different wattage in the same chassis. After replacement, confirm the redundancy status returns to fully redundant in the BMC and clear the event. Keep the old PSU for warranty return with the serial number recorded.
