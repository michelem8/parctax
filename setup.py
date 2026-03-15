from setuptools import setup, find_packages

setup(
    name="parctax",
    version="1.0.0",
    description="Tax filing tool for a Miami dog accessories brand selling on Etsy, Shopify, Faire, TikTok, Instagram, and in-person",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "pandas>=2.0.0",
        "tabulate>=0.9.0",
        "click>=8.1.0",
        "python-dateutil>=2.8.2",
        "rich>=13.0.0",
    ],
    entry_points={
        "console_scripts": [
            "parctax=parctax.cli:main",
        ],
    },
)
