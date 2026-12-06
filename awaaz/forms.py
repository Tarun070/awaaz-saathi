"""Practice forms that Awaaz Saathi can fill.

These are simplified practice forms modelled on the fields that common Indian
government forms ask for. They are NOT official forms, and the app never
submits anything anywhere: the person gets a filled practice copy to check and
take to a Common Service Centre, ration office or enrolment centre.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# kind -> what the validator in validate.py expects
KINDS = ("name", "text", "address", "date", "mobile", "pincode", "aadhaar", "number", "choice", "yesno")

STATES = (
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep",
    "Puducherry",
)


@dataclass(frozen=True)
class FormField:
    id: str
    label_en: str
    label_hi: str
    kind: str
    required: bool = True
    choices: Tuple[str, ...] = ()
    hint: str = ""  # extra guidance for Claude, in English
    min_value: Optional[int] = None
    max_value: Optional[int] = None

    @property
    def sensitive(self) -> bool:
        return self.kind in ("aadhaar", "mobile")

    def label(self, lang: str) -> str:
        return self.label_hi if lang == "hi" else self.label_en


@dataclass(frozen=True)
class FormSpec:
    id: str
    title_en: str
    title_hi: str
    purpose: str
    fields: Tuple[FormField, ...]
    min_age: Optional[int] = None  # checked against date_of_birth, as a warning only

    def title(self, lang: str) -> str:
        return self.title_hi if lang == "hi" else self.title_en

    def get(self, field_id: str) -> Optional[FormField]:
        return next((f for f in self.fields if f.id == field_id), None)

    def missing(self, values: Dict[str, str]) -> List[FormField]:
        return [f for f in self.fields if f.required and not values.get(f.id)]


_name = lambda id_, en, hi, **kw: FormField(id_, en, hi, "name", **kw)  # noqa: E731
_state = FormField("state", "State", "राज्य", "choice", choices=STATES)
_district = FormField("district", "District", "ज़िला", "text")
_pincode = FormField("pincode", "PIN code", "पिन कोड", "pincode")
_mobile = FormField("mobile", "Mobile number", "मोबाइल नंबर", "mobile")
_aadhaar = FormField("aadhaar_number", "Aadhaar number", "आधार नंबर", "aadhaar")
_gender = FormField("gender", "Gender", "लिंग", "choice", choices=("Female", "Male", "Transgender"))
_dob = FormField("date_of_birth", "Date of birth", "जन्म तिथि", "date",
                 hint="If the person gives only their age or year, ask for the full date; if they don't know it, write 01/01/<year> and say so.")

FORMS: Dict[str, FormSpec] = {
    "address_update": FormSpec(
        id="address_update",
        title_en="Address update request (Aadhaar-style)",
        title_hi="पता बदलने का अनुरोध (आधार जैसा)",
        purpose="Update the home address on an identity record after moving house.",
        fields=(
            _name("full_name", "Full name", "पूरा नाम"),
            _aadhaar,
            _mobile,
            FormField("house", "House / flat number", "मकान / फ़्लैट नंबर", "text"),
            FormField("street", "Street, area or locality", "गली, मोहल्ला या इलाका", "text"),
            FormField("landmark", "Landmark", "पास की पहचान वाली जगह", "text", required=False),
            FormField("village_town", "Village or town", "गाँव या शहर", "text"),
            _district,
            _state,
            _pincode,
            FormField(
                "proof_document", "Proof of address", "पते का सबूत", "choice",
                choices=("Ration card", "Voter ID", "Bank passbook", "Electricity bill", "Rent agreement", "Passport"),
            ),
        ),
    ),
    "ration_card": FormSpec(
        id="ration_card",
        title_en="New ration card application",
        title_hi="नया राशन कार्ड आवेदन",
        purpose="Apply for a new household ration card for subsidised food grains.",
        fields=(
            _name("head_of_family", "Head of family", "परिवार के मुखिया का नाम"),
            _gender,
            _dob,
            _mobile,
            FormField("address", "Full address", "पूरा पता", "address",
                      hint="House number, street, village or town, in one line."),
            _district,
            _state,
            _pincode,
            FormField("family_members", "Number of family members", "परिवार के सदस्यों की संख्या", "number",
                      min_value=1, max_value=30),
            FormField("annual_income", "Annual family income (Rs)", "परिवार की सालाना आमदनी (रुपये)", "number",
                      min_value=0, max_value=100_000_000,
                      hint="If the person gives a monthly income, multiply by 12 and say so in your reply."),
            FormField("card_category", "Card category requested", "कौन सा कार्ड चाहिए", "choice",
                      choices=("APL", "BPL", "AAY", "Not sure"),
                      hint="APL = above poverty line, BPL = below poverty line, AAY = Antyodaya. If unsure, choose 'Not sure'."),
            FormField("lpg_connection", "Has an LPG gas connection", "क्या गैस कनेक्शन है", "yesno"),
        ),
    ),
    "old_age_pension": FormSpec(
        id="old_age_pension",
        title_en="Old-age pension application",
        title_hi="वृद्धावस्था पेंशन आवेदन",
        purpose="Apply for a monthly old-age pension for a person aged 60 or more.",
        min_age=60,
        fields=(
            _name("applicant_name", "Applicant's name", "आवेदक का नाम"),
            _name("relative_name", "Father's or husband's name", "पिता या पति का नाम"),
            _gender,
            _dob,
            _aadhaar,
            _mobile,
            FormField("address", "Full address", "पूरा पता", "address"),
            _district,
            _state,
            _pincode,
            FormField("has_bank_account", "Has a bank or post office account", "क्या बैंक या डाकघर में खाता है", "yesno"),
            FormField("bank_name", "Bank or post office name", "बैंक या डाकघर का नाम", "text", required=False,
                      hint="Only the name of the bank and branch. Never ask for the account number, PIN, OTP or card details."),
            FormField("lives_alone", "Lives alone", "क्या अकेले रहते हैं", "yesno", required=False),
        ),
    ),
}


def get_form(form_id: str) -> FormSpec:
    try:
        return FORMS[form_id]
    except KeyError:
        raise KeyError(f"Unknown form {form_id!r}. Choose one of: {', '.join(FORMS)}") from None
