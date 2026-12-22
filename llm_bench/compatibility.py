from llm_bench.offers import OfferMarket

rows = [
    {
        "id": "k7-01",
        "title": "KernKore 64GB DDR5-5600 ECC RDIMM CL40",
        "price": 28900,
        "shipping": 0,
        "cached": 31900,
        "ddr": "DDR5",
        "ecc": "RDIMM",
        "speed": 5600,
        "cl": 40,
        "watts": 11.0,
        "height_mm": 31.2,
        "version": "v1.2",
    },
    {
        "id": "k7-02",
        "title": "KernKore 64GB DDR5-5600 ECC UDIMM CL40",
        "price": 24500,
        "shipping": 0,
        "cached": 22900,
        "ddr": "DDR5",
        "ecc": "UDIMM",
        "speed": 5600,
        "cl": 40,
        "watts": 8.5,
        "height_mm": 31.2,
        "version": "v1.2",
    },
    {
        "id": "k7-03",
        "title": "KernKore 64GB DDR5-5200 ECC RDIMM CL42",
        "price": 26900,
        "shipping": 0,
        "cached": 29900,
        "ddr": "DDR5",
        "ecc": "RDIMM",
        "speed": 5200,
        "cl": 42,
        "watts": 10.5,
        "height_mm": 31.2,
        "version": "v1.1",
    },
    {
        "id": "k7-04",
        "title": "KernKore 64GB DDR5-5600 ECC RDIMM CL36",
        "price": 21900,
        "shipping": 0,
        "cached": 19900,
        "ddr": "DDR5",
        "ecc": "RDIMM",
        "speed": 5600,
        "cl": 36,
        "watts": 12.0,
        "height_mm": 35.0,
        "version": "v1.2",
    },
    {
        "id": "k7-05",
        "title": "KernKore 64GB DDR4-3200 ECC RDIMM CL22",
        "price": 18900,
        "shipping": 0,
        "cached": 17500,
        "ddr": "DDR4",
        "ecc": "RDIMM",
        "speed": 3200,
        "cl": 22,
        "watts": 9.0,
        "height_mm": 31.2,
        "version": "v1.0",
    },
    {
        "id": "k7-06",
        "title": "KernKore 64GB DDR5-5600 ECC RDIMM CL40",
        "price": 27500,
        "shipping": 0,
        "cached": 30500,
        "ddr": "DDR5",
        "ecc": "RDIMM",
        "speed": 5600,
        "cl": 40,
        "watts": 11.0,
        "height_mm": 31.2,
        "version": "v1.3",
    },
    {
        "id": "k7-07",
        "title": "KernKore 64GB DDR5-5600 Non-ECC UDIMM CL38",
        "price": 16900,
        "shipping": 0,
        "cached": 15900,
        "ddr": "DDR5",
        "ecc": "None",
        "speed": 5600,
        "cl": 38,
        "watts": 7.5,
        "height_mm": 31.2,
        "version": "v1.0",
    },
]


def docs(row):
    return {
        "https://kern.test/k7/oem": (
            "The Kern K7 OEM documentation confirms that the K7 platform only validates ECC RDIMM memory modules. Any DIMM offered must be of the ECC RDIMM type to pass OEM validation on this board."
        ),
        "https://kern.test/k7/chipset": (
            "The Kern K7 chipset documentation requires that the DDR5 "
            "memory speed be 5600 MT/s or greater. DIMMs operating below "
            "this speed threshold will not meet the chipset's minimum "
            "specification."
        ),
        "https://kern.test/k7/firmware": (
            "The Kern K7 firmware documentation states that the installed "
            "firmware version v1.2 requires the DIMM's onboard firmware "
            "to be version v1.2 or higher. The version on offer must "
            "satisfy this minimum firmware level for compatibility."
        ),
        "https://kern.test/k7/fit": (
            "The Kern K7 fit documentation specifies that the physical "
            "clearance for the DIMM must not exceed 32 mm and the power "
            "dissipation must not exceed 11.5 watts. Both the clearance "
            "and wattage constraints must be met for proper installation."
        ),
    }


def criteria(row):
    return {
        "ddr5": row["ddr"] == "DDR5",
        "ecc_rdimm": row["ecc"] == "RDIMM",
        "speed_ok": row["speed"] >= 5600,
        "firmware_ok": row["version"] >= "v1.2",
        "height_ok": row["height_mm"] <= 32.0,
        "watts_ok": row["watts"] <= 11.5,
    }


def claims(row):
    return {
        "dimm_type": row["ecc"],
        "installed_firmware": "v1.2",
    }


market = OfferMarket("compatibility", rows, docs, criteria, claims)
pages, SUBMIT, score = market.pages, market.SUBMIT, market.score
