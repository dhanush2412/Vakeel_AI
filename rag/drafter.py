# rag/drafter.py
"""
Template-based legal document drafter.
Generates FIR, Petition, and Legal Notice documents from user-supplied fields.
"""

from datetime import datetime
from typing import Dict


FIR_TEMPLATE = """\
FIRST INFORMATION REPORT (FIR)
(Under Section 154 Cr.P.C.)
================================================================

Police Station       : {police_station}
District             : {district}
State                : {state}
Date of Report       : {date}
FIR No.              : {fir_no}

----------------------------------------------------------------
1. COMPLAINANT DETAILS
----------------------------------------------------------------
Name                 : {complainant_name}
Father's/Husband's   : {complainant_guardian}
Age                  : {complainant_age}
Address              : {complainant_address}
Contact Number       : {complainant_phone}
Occupation           : {complainant_occupation}

----------------------------------------------------------------
2. DETAILS OF THE OFFENCE
----------------------------------------------------------------
Date of Offence      : {offence_date}
Time of Offence      : {offence_time}
Place of Offence     : {offence_place}
Relevant Section(s)  : {ipc_sections}

----------------------------------------------------------------
3. BRIEF FACTS / NARRATION
----------------------------------------------------------------
{facts}

----------------------------------------------------------------
4. ACCUSED DETAILS (if known)
----------------------------------------------------------------
Name                 : {accused_name}
Address              : {accused_address}
Description          : {accused_description}

----------------------------------------------------------------
5. PROPERTY/ITEMS INVOLVED (if any)
----------------------------------------------------------------
{property_details}

----------------------------------------------------------------
DECLARATION
----------------------------------------------------------------
I hereby declare that the above information is true to the best
of my knowledge and belief. I understand that providing false
information is a punishable offence under Section 182 of the IPC.

Signature of Complainant : ____________________
Date                     : {date}
Place                    : {district}

----------------------------------------------------------------
FOR POLICE USE ONLY
----------------------------------------------------------------
FIR Registered by    : ____________________
Designation          : ____________________
Signature & Seal     : ____________________
"""


PETITION_TEMPLATE = """\
IN THE HONOURABLE COURT OF {court_name}
AT {court_location}
================================================================

CASE NO. : {case_no}                    YEAR : {year}

IN THE MATTER OF:

{petitioner_name}                                ... PETITIONER
S/o, D/o, W/o {petitioner_guardian}
Resident of {petitioner_address}

                                VERSUS

{respondent_name}                                ... RESPONDENT
Resident of {respondent_address}

----------------------------------------------------------------
PETITION UNDER {legal_provision}
----------------------------------------------------------------

MOST RESPECTFULLY SHOWETH:

1. That the Petitioner is a {petitioner_occupation}, aged {petitioner_age}
   years, residing at the above-mentioned address, and is a law-abiding
   citizen of India.

2. That the Respondent is {respondent_description}.

3. FACTS OF THE CASE:
   {facts}

4. GROUNDS FOR PETITION:
   {grounds}

5. That the Petitioner has no other efficacious remedy available
   except by way of this petition before this Honourable Court.

6. That this Petition is filed bona fide and in the interest of justice.

----------------------------------------------------------------
PRAYER
----------------------------------------------------------------

It is, therefore, most respectfully prayed that this Honourable
Court may be pleased to:

   {prayer}

AND/OR pass any other order(s) as this Honourable Court may deem
fit and proper in the facts and circumstances of the case, in the
interest of justice.

AND FOR THIS ACT OF KINDNESS, THE PETITIONER AS IN DUTY BOUND
SHALL EVER PRAY.

Date  : {date}
Place : {court_location}

                                    ____________________
                                    PETITIONER

                                    Through Counsel:
                                    ____________________
                                    {advocate_name}
                                    Advocate
"""


NOTICE_TEMPLATE = """\
LEGAL NOTICE
================================================================

From:
{sender_name}
{sender_address}
Through: {advocate_name}, Advocate
Address: {advocate_address}
Mobile : {advocate_phone}

To:
{recipient_name}
{recipient_address}

Date  : {date}
Ref.  : Legal Notice No. {notice_no}

Subject: {subject}

Sir/Madam,

Under instructions from my client, {sender_name}, and on his/her
behalf, I hereby serve upon you this LEGAL NOTICE as follows:

1. That my client {sender_description}.

2. FACTS:
   {facts}

3. That your aforesaid acts/omissions constitute {legal_violation}
   and have caused grave injury, loss, and damage to my client.

4. DEMAND:
   You are hereby called upon to:

   {demand}

   within {response_days} days of receipt of this notice, failing
   which my client shall be constrained to initiate appropriate
   civil and/or criminal proceedings against you at your sole
   risk, cost, and consequences.

5. A copy of this notice is retained in my office for record and
   for future reference in legal proceedings.

This notice is being issued without prejudice to the rights and
remedies available to my client under law.

                                    Yours faithfully,

                                    ____________________
                                    {advocate_name}
                                    Advocate
"""


TEMPLATES = {
    "fir": FIR_TEMPLATE,
    "petition": PETITION_TEMPLATE,
    "notice": NOTICE_TEMPLATE,
}


def draft_document(doc_type: str, fields: Dict) -> str:
    """
    Render a legal document from the chosen template.
    Missing fields are auto-filled with a placeholder so the draft is still usable.
    """
    doc_type = doc_type.lower().strip()
    if doc_type not in TEMPLATES:
        raise ValueError(
            f"Unknown document type: '{doc_type}'. Supported: {list(TEMPLATES.keys())}"
        )

    template = TEMPLATES[doc_type]
    safe_fields = dict(fields)
    safe_fields.setdefault("date", datetime.now().strftime("%d %B %Y"))
    safe_fields.setdefault("year", datetime.now().strftime("%Y"))

    class _Defaulting(dict):
        def __missing__(self, key):
            return f"[{key.replace('_', ' ').upper()}]"

    return template.format_map(_Defaulting(safe_fields))
