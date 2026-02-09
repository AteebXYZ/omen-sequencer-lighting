from setuptools import setup, find_packages

setup(
    name="omen-sequencer-rgb",
    version="0.1.0",
    description="HP Omen Sequencer RGB Controller",
    author="Ateeb Muhammad",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "hidapi",
    ],
    include_package_data=True,
    package_data={
        "omen_sequencer_rgb": ["*.json"],
    },
    entry_points={
        "console_scripts": [
            "omen-sequencer-rgb=omen_sequencer_rgb.controller:main",
        ],
    },
)
