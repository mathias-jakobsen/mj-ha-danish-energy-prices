"""Danish electricity grid operators (netselskaber) for DataHub Pricelist lookups."""

from __future__ import annotations

from typing import TypedDict

from .const import CHARGE_OWNER_NONE


class ChargeOwnerConfig(TypedDict):
    """Metadata required to query a Danish grid operator's C-customer tariff in DataHub."""

    gln: str
    company: str
    charge_type_codes: list[str]
    charge_types: list[str]


CHARGE_OWNERS: dict[str, ChargeOwnerConfig] = {
    "Aal El-Net": {
        "gln": "5790001095451",
        "company": "Aal El-Net A.m.b.A",
        "charge_type_codes": ["AAL-NT-05", "AAL-NTR05"],
        "charge_types": ["D03"],
    },
    "Cerius": {
        "gln": "5790000705184",
        "company": "Cerius A/S",
        "charge_type_codes": ["30TR_C_ET", "30RE_C_ET"],
        "charge_types": ["D03"],
    },
    "Dinel": {
        "gln": "5790000610099",
        "company": "Dinel A/S",
        "charge_type_codes": ["TCL>100_02"],
        "charge_types": ["D03"],
    },
    "Elektrus": {
        "gln": "5790000836239",
        "company": "Elektrus A/S",
        "charge_type_codes": ["6000091"],
        "charge_types": ["D03"],
    },
    "Elinord": {
        "gln": "5790001095277",
        "company": "Elinord A/S",
        "charge_type_codes": ["43300"],
        "charge_types": ["D03"],
    },
    "El-net Kongerslev": {
        "gln": "5790002502699",
        "company": "El-net Kongerslev A/S",
        "charge_type_codes": ["C-Tarif"],
        "charge_types": ["D03"],
    },
    "Elnet Midt": {
        "gln": "5790001100520",
        "company": "Elnet Midt A/S",
        "charge_type_codes": ["T3001"],
        "charge_types": ["D03"],
    },
    "FLOW Elnet": {
        "gln": "5790000392551",
        "company": "FLOW Elnet A/S",
        "charge_type_codes": ["FE1 NT-01"],
        "charge_types": ["D03"],
    },
    "Forsyning Elnet": {
        "gln": "5790001088309",
        "company": "Forsyning Elnet A/S",
        "charge_type_codes": ["STR-NT-03", "STR-NT-02"],
        "charge_types": ["D03"],
    },
    "Grindsted Elnet": {
        "gln": "5790000681105",
        "company": "Grindsted Elnet A/S",
        "charge_type_codes": ["GEV-NT-01", "GEV-NTR01", "GEV-NT-11"],
        "charge_types": ["D03"],
    },
    "Hammel Elforsyning Net": {
        "gln": "5790001090166",
        "company": "Hammel Elforsyning Net A/S",
        "charge_type_codes": ["C-Tarif"],
        "charge_types": ["D03"],
    },
    "Hurup Elværk Net": {
        "gln": "5790000610839",
        "company": "Hurup Elværk Net A/S",
        "charge_type_codes": ["HEV-NT-01T"],
        "charge_types": ["D03"],
    },
    "Ikast El Net": {
        "gln": "5790000682102",
        "company": "Ikast El Net A/S",
        "charge_type_codes": ["IEV-NT-01"],
        "charge_types": ["D03"],
    },
    "Konstant": {
        "gln": "5790000704842",
        "company": "Konstant Net A/S",
        "charge_type_codes": ["C_FBTNTR_B", "C_FBTNTR_R"],
        "charge_types": ["D03"],
    },
    "L-Net": {
        "gln": "5790001090111",
        "company": "L-Net A/S",
        "charge_type_codes": ["3000"],
        "charge_types": ["D03"],
    },
    "Midtfyns Elforsyning": {
        "gln": "5790001089023",
        "company": "Midtfyns Elforsyning A.m.b.A",
        "charge_type_codes": ["TNT15000"],
        "charge_types": ["D03"],
    },
    "N1": {
        "gln": "5790001089030",
        "company": "N1 A/S",
        "charge_type_codes": ["CD"],
        "charge_types": ["D03"],
    },
    "Netselskabet Elværk": {
        "gln": "5790000681358",
        "company": "Netselskabet Elværk A/S",
        "charge_type_codes": ["5NCFF"],
        "charge_types": ["D03"],
    },
    "Nord Energi Net": {
        "gln": "5790000610877",
        "company": "Nord Energi Net A/S",
        "charge_type_codes": ["TAC"],
        "charge_types": ["D03"],
    },
    "NOE Net": {
        "gln": "5790000395620",
        "company": "NOE Net A/S",
        "charge_type_codes": ["30030"],
        "charge_types": ["D03"],
    },
    "Radius": {
        "gln": "5790000705689",
        "company": "Radius Elnet A/S",
        "charge_type_codes": ["DT_C_01"],
        "charge_types": ["D03"],
    },
    "RAH": {
        "gln": "5790000681327",
        "company": "RAH Net A/S",
        "charge_type_codes": ["RAH-C"],
        "charge_types": ["D03"],
    },
    "Ravdex": {
        "gln": "5790000836727",
        "company": "Ravdex A/S",
        "charge_type_codes": ["NT-C"],
        "charge_types": ["D03"],
    },
    "Sunds Net": {
        "gln": "5790001095444",
        "company": "Sunds Net A.m.b.A",
        "charge_type_codes": ["SEF-NT-05", "SEF-NT-05R"],
        "charge_types": ["D03"],
    },
    "Tarm Elværk Net": {
        "gln": "5790000706419",
        "company": "Tarm Elværk Net A/S",
        "charge_type_codes": ["TEV-NT-01T", "TEV-NT-01R"],
        "charge_types": ["D03"],
    },
    "TREFOR El-net": {
        "gln": "5790000392261",
        "company": "TREFOR El-net A/S",
        "charge_type_codes": ["C"],
        "charge_types": ["D03"],
    },
    "TREFOR El-net Øst": {
        "gln": "5790000706686",
        "company": "TREFOR El-net Øst A/S",
        "charge_type_codes": ["46"],
        "charge_types": ["D03"],
    },
    "Veksel": {
        "gln": "5790001088217",
        "company": "Veksel A/S",
        "charge_type_codes": ["NT-10"],
        "charge_types": ["D03"],
    },
    "Vores Elnet": {
        "gln": "5790000610976",
        "company": "Vores Elnet A/S",
        "charge_type_codes": ["TNT1009"],
        "charge_types": ["D03"],
    },
    "Zeanet": {
        "gln": "5790001089375",
        "company": "Zeanet A/S",
        "charge_type_codes": ["43110"],
        "charge_types": ["D03"],
    },
}

CHARGE_OWNER_OPTIONS: list[str] = [CHARGE_OWNER_NONE] + sorted(CHARGE_OWNERS.keys())
