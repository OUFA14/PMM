FAULTS={
"Elevator_Bearing_Wear":(65,70,"High","Inspect traction-machine bearings, vibration source, lubrication and alignment."),
"Elevator_Motor_Overheating":(80,85,"High","Inspect drive motor cooling, winding temperature, current draw and ventilation."),
"Elevator_Brake_Door_Mechanism_Fault":(95,100,"Critical","Inspect brake and door mechanism immediately, including interlocks and actuation."),
"HVAC_Compressor_Overheating":(75,55,"High","Inspect compressor temperature, oil, cooling, load and current."),
"HVAC_Fan_Bearing_Fault":(55,35,"Moderate","Inspect fan bearing, shaft alignment, lubrication and vibration."),
"HVAC_Refrigerant_Pressure_Fault":(60,40,"Moderate","Inspect refrigerant circuit, pressure, leaks, expansion device and valves."),
"Water_Pump_Cavitation":(70,55,"High","Inspect suction pressure, inlet restriction, impeller and cavitation conditions."),
"Water_Pump_Bearing_Failure":(70,55,"High","Inspect pump bearings, lubrication, alignment and coupling."),
"Water_Leak_Pressure_Loss":(65,65,"High","Inspect pipe network, valves, seals and pressure-loss locations."),
"Electrical_Overload":(90,95,"Critical","Inspect load distribution, current draw, protection devices and thermal condition."),
"Electrical_Power_Instability":(75,80,"High","Inspect voltage quality, phase balance, harmonics and unstable loads."),
"Electrical_Connection_Overheating":(90,95,"Critical","Inspect terminals, connections, torque, insulation and thermal hotspots immediately.")}
FAULTS["Unknown_Fault"]=(70,70,"High","Perform a broad technician inspection; diagnosis confidence is insufficient to isolate one component.")
FAULTS_BY_ASSET={a:[f for f in FAULTS if f.startswith(a)] for a in ("Elevator","HVAC","Water","Electrical")}
