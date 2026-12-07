# Quenting Q4.8 — Opt-In Combined Same-Qubit Drives

## Scope

Q4.8 extends absolute-time schedules with an explicit additive-control mode for overlapping pulses on the same qubit. The default remains disabled. When enabled, active drive vectors are summed in the rotating frame before one exact two-level update is applied for that time segment.

## API and behavior

- Construct `PulseSchedule(qubits, combine_same_qubit_drives=True)` to opt in.
- For each active pulse, the simulator forms X/Y drive components from amplitude and phase and adds the detuning component.
- The combined vector is propagated as one constant Hamiltonian over each shared time segment.
- Schedules without the opt-in flag continue to reject overlapping same-qubit pulses.
- Schedule interchange schema version 2 records the opt-in flag. Version 1 schedules remain importable and default to the safe non-combining mode.

## Physics boundary

The additive Hamiltonian assumes all overlapping controls act in the same declared rotating frame and that their control terms superpose linearly. It is a mathematical model, not a claim that a particular instrument implements this behavior. Coupling to other qubits, crosstalk, leakage, nonlinear control response and hardware calibration remain outside this model. Users must explicitly opt in and independently validate the assumption for any selected platform.
