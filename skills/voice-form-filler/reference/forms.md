# Practice form fields

Generated from `awaaz/forms.py`. Ask for required fields first, in this order.

## Address update request (Aadhaar-style) (पता बदलने का अनुरोध (आधार जैसा))

Update the home address on an identity record after moving house.

| Field | Hindi | Rule | Required |
|---|---|---|---|
| Full name | पूरा नाम | a person's name; Roman letters | yes |
| Aadhaar number | आधार नंबर | 12 digits | yes |
| Mobile number | मोबाइल नंबर | 10 digits starting 6-9 | yes |
| House / flat number | मकान / फ़्लैट नंबर | short text; Roman letters | yes |
| Street, area or locality | गली, मोहल्ला या इलाका | short text; Roman letters | yes |
| Landmark | पास की पहचान वाली जगह | short text; Roman letters | no |
| Village or town | गाँव या शहर | short text; Roman letters | yes |
| District | ज़िला | short text; Roman letters | yes |
| State | राज्य | exactly one of the options: any Indian state or UT | yes |
| PIN code | पिन कोड | 6 digits | yes |
| Proof of address | पते का सबूत | exactly one of the options: Ration card, Voter ID, Bank passbook, Electricity bill, Rent agreement, Passport | yes |

## New ration card application (नया राशन कार्ड आवेदन)

Apply for a new household ration card for subsidised food grains.

| Field | Hindi | Rule | Required |
|---|---|---|---|
| Head of family | परिवार के मुखिया का नाम | a person's name; Roman letters | yes |
| Gender | लिंग | exactly one of the options: Female, Male, Transgender | yes |
| Date of birth | जन्म तिथि | DD/MM/YYYY. If the person gives only their age or year, ask for the full date; if they don't know it, write 01/01/<year> and say so. | yes |
| Mobile number | मोबाइल नंबर | 10 digits starting 6-9 | yes |
| Full address | पूरा पता | one line; Roman letters. House number, street, village or town, in one line. | yes |
| District | ज़िला | short text; Roman letters | yes |
| State | राज्य | exactly one of the options: any Indian state or UT | yes |
| PIN code | पिन कोड | 6 digits | yes |
| Number of family members | परिवार के सदस्यों की संख्या | digits only | yes |
| Annual family income (Rs) | परिवार की सालाना आमदनी (रुपये) | digits only. If the person gives a monthly income, multiply by 12 and say so in your reply. | yes |
| Card category requested | कौन सा कार्ड चाहिए | exactly one of the options: APL, BPL, AAY, Not sure. APL = above poverty line, BPL = below poverty line, AAY = Antyodaya. If unsure, choose 'Not sure'. | yes |
| Has an LPG gas connection | क्या गैस कनेक्शन है | Yes or No | yes |

## Old-age pension application (वृद्धावस्था पेंशन आवेदन)

Apply for a monthly old-age pension for a person aged 60 or more.

| Field | Hindi | Rule | Required |
|---|---|---|---|
| Applicant's name | आवेदक का नाम | a person's name; Roman letters | yes |
| Father's or husband's name | पिता या पति का नाम | a person's name; Roman letters | yes |
| Gender | लिंग | exactly one of the options: Female, Male, Transgender | yes |
| Date of birth | जन्म तिथि | DD/MM/YYYY. If the person gives only their age or year, ask for the full date; if they don't know it, write 01/01/<year> and say so. | yes |
| Aadhaar number | आधार नंबर | 12 digits | yes |
| Mobile number | मोबाइल नंबर | 10 digits starting 6-9 | yes |
| Full address | पूरा पता | one line; Roman letters | yes |
| District | ज़िला | short text; Roman letters | yes |
| State | राज्य | exactly one of the options: any Indian state or UT | yes |
| PIN code | पिन कोड | 6 digits | yes |
| Has a bank or post office account | क्या बैंक या डाकघर में खाता है | Yes or No | yes |
| Bank or post office name | बैंक या डाकघर का नाम | short text; Roman letters. Only the name of the bank and branch. Never ask for the account number, PIN, OTP or card details. | no |
| Lives alone | क्या अकेले रहते हैं | Yes or No | no |
