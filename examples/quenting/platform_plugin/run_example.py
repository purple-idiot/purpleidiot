"""Run the synthetic plugin lifecycle; the platform must be chosen by the user."""
import argparse

from idiot import quenting
from examples.quenting.platform_plugin import SyntheticParameterPassthroughPlugin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--platform",
        required=True,
        choices=("superconducting", "trapped_ion", "neutral_atom", "silicon_spin", "photonic"),
        help="platform selected by the application/user; no default is assumed",
    )
    parser.add_argument("--value", type=float, default=12.5)
    parser.add_argument("--unit", default="arb")
    args = parser.parse_args()

    device = quenting.DeviceDigitalTwin(
        device_id="synthetic-demo-device",
        platform=args.platform,
        qubits=1,
        parameters=(
            quenting.DeviceParameter(
                name="demo_input",
                value=args.value,
                unit=args.unit,
                source="synthetic-example",
                method="user-supplied demonstration value",
            ),
        ),
        metadata=(("data_kind", "synthetic_example"),),
    )
    plugin = SyntheticParameterPassthroughPlugin(
        model_id="example.synthetic-passthrough",
        platform=args.platform,
        parameter_name="demo_input",
        parameter_unit=args.unit,
    )
    registry = quenting.PlatformModelRegistry()
    registry.register(plugin)

    print("Available models:", [item.model_id for item in registry.list_models()])
    selected = registry.select(plugin.capabilities.model_id, device)
    result = selected.evaluate(device)
    print(result.as_dict())
    print("NOTE: this is a synthetic pass-through example, not a physical prediction.")


if __name__ == "__main__":
    main()
