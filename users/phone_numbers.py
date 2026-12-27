import re

from django import forms


# Tanzania is intentionally first; the remaining entries are ordered by country.
COUNTRY_CALLING_CODES = [
    ("255", "Tanzania (+255)"),
    ("93", "Afghanistan (+93)"),
    ("355", "Albania (+355)"),
    ("213", "Algeria (+213)"),
    ("376", "Andorra (+376)"),
    ("244", "Angola (+244)"),
    ("54", "Argentina (+54)"),
    ("374", "Armenia (+374)"),
    ("61", "Australia (+61)"),
    ("43", "Austria (+43)"),
    ("994", "Azerbaijan (+994)"),
    ("973", "Bahrain (+973)"),
    ("880", "Bangladesh (+880)"),
    ("375", "Belarus (+375)"),
    ("32", "Belgium (+32)"),
    ("501", "Belize (+501)"),
    ("229", "Benin (+229)"),
    ("975", "Bhutan (+975)"),
    ("591", "Bolivia (+591)"),
    ("387", "Bosnia and Herzegovina (+387)"),
    ("267", "Botswana (+267)"),
    ("55", "Brazil (+55)"),
    ("673", "Brunei (+673)"),
    ("359", "Bulgaria (+359)"),
    ("226", "Burkina Faso (+226)"),
    ("257", "Burundi (+257)"),
    ("855", "Cambodia (+855)"),
    ("237", "Cameroon (+237)"),
    ("1", "Canada / United States (+1)"),
    ("238", "Cape Verde (+238)"),
    ("236", "Central African Republic (+236)"),
    ("235", "Chad (+235)"),
    ("56", "Chile (+56)"),
    ("86", "China (+86)"),
    ("57", "Colombia (+57)"),
    ("269", "Comoros (+269)"),
    ("242", "Congo (+242)"),
    ("243", "Congo, Democratic Republic (+243)"),
    ("506", "Costa Rica (+506)"),
    ("385", "Croatia (+385)"),
    ("53", "Cuba (+53)"),
    ("357", "Cyprus (+357)"),
    ("420", "Czech Republic (+420)"),
    ("45", "Denmark (+45)"),
    ("253", "Djibouti (+253)"),
    ("593", "Ecuador (+593)"),
    ("20", "Egypt (+20)"),
    ("503", "El Salvador (+503)"),
    ("240", "Equatorial Guinea (+240)"),
    ("291", "Eritrea (+291)"),
    ("372", "Estonia (+372)"),
    ("268", "Eswatini (+268)"),
    ("251", "Ethiopia (+251)"),
    ("679", "Fiji (+679)"),
    ("358", "Finland (+358)"),
    ("33", "France (+33)"),
    ("241", "Gabon (+241)"),
    ("220", "Gambia (+220)"),
    ("995", "Georgia (+995)"),
    ("49", "Germany (+49)"),
    ("233", "Ghana (+233)"),
    ("30", "Greece (+30)"),
    ("502", "Guatemala (+502)"),
    ("224", "Guinea (+224)"),
    ("245", "Guinea-Bissau (+245)"),
    ("592", "Guyana (+592)"),
    ("509", "Haiti (+509)"),
    ("504", "Honduras (+504)"),
    ("852", "Hong Kong (+852)"),
    ("36", "Hungary (+36)"),
    ("354", "Iceland (+354)"),
    ("91", "India (+91)"),
    ("62", "Indonesia (+62)"),
    ("98", "Iran (+98)"),
    ("964", "Iraq (+964)"),
    ("353", "Ireland (+353)"),
    ("972", "Israel (+972)"),
    ("39", "Italy (+39)"),
    ("225", "Ivory Coast (+225)"),
    ("81", "Japan (+81)"),
    ("962", "Jordan (+962)"),
    ("7", "Kazakhstan / Russia (+7)"),
    ("254", "Kenya (+254)"),
    ("965", "Kuwait (+965)"),
    ("996", "Kyrgyzstan (+996)"),
    ("856", "Laos (+856)"),
    ("371", "Latvia (+371)"),
    ("961", "Lebanon (+961)"),
    ("266", "Lesotho (+266)"),
    ("231", "Liberia (+231)"),
    ("218", "Libya (+218)"),
    ("423", "Liechtenstein (+423)"),
    ("370", "Lithuania (+370)"),
    ("352", "Luxembourg (+352)"),
    ("261", "Madagascar (+261)"),
    ("265", "Malawi (+265)"),
    ("60", "Malaysia (+60)"),
    ("960", "Maldives (+960)"),
    ("223", "Mali (+223)"),
    ("356", "Malta (+356)"),
    ("222", "Mauritania (+222)"),
    ("230", "Mauritius (+230)"),
    ("52", "Mexico (+52)"),
    ("373", "Moldova (+373)"),
    ("377", "Monaco (+377)"),
    ("976", "Mongolia (+976)"),
    ("382", "Montenegro (+382)"),
    ("212", "Morocco (+212)"),
    ("258", "Mozambique (+258)"),
    ("95", "Myanmar (+95)"),
    ("264", "Namibia (+264)"),
    ("977", "Nepal (+977)"),
    ("31", "Netherlands (+31)"),
    ("64", "New Zealand (+64)"),
    ("505", "Nicaragua (+505)"),
    ("227", "Niger (+227)"),
    ("234", "Nigeria (+234)"),
    ("850", "North Korea (+850)"),
    ("389", "North Macedonia (+389)"),
    ("47", "Norway (+47)"),
    ("968", "Oman (+968)"),
    ("92", "Pakistan (+92)"),
    ("507", "Panama (+507)"),
    ("675", "Papua New Guinea (+675)"),
    ("595", "Paraguay (+595)"),
    ("51", "Peru (+51)"),
    ("63", "Philippines (+63)"),
    ("48", "Poland (+48)"),
    ("351", "Portugal (+351)"),
    ("974", "Qatar (+974)"),
    ("40", "Romania (+40)"),
    ("250", "Rwanda (+250)"),
    ("966", "Saudi Arabia (+966)"),
    ("221", "Senegal (+221)"),
    ("381", "Serbia (+381)"),
    ("248", "Seychelles (+248)"),
    ("232", "Sierra Leone (+232)"),
    ("65", "Singapore (+65)"),
    ("421", "Slovakia (+421)"),
    ("386", "Slovenia (+386)"),
    ("252", "Somalia (+252)"),
    ("27", "South Africa (+27)"),
    ("82", "South Korea (+82)"),
    ("211", "South Sudan (+211)"),
    ("34", "Spain (+34)"),
    ("94", "Sri Lanka (+94)"),
    ("249", "Sudan (+249)"),
    ("597", "Suriname (+597)"),
    ("46", "Sweden (+46)"),
    ("41", "Switzerland (+41)"),
    ("963", "Syria (+963)"),
    ("886", "Taiwan (+886)"),
    ("992", "Tajikistan (+992)"),
    ("66", "Thailand (+66)"),
    ("670", "Timor-Leste (+670)"),
    ("228", "Togo (+228)"),
    ("216", "Tunisia (+216)"),
    ("90", "Turkey (+90)"),
    ("993", "Turkmenistan (+993)"),
    ("256", "Uganda (+256)"),
    ("380", "Ukraine (+380)"),
    ("971", "United Arab Emirates (+971)"),
    ("44", "United Kingdom (+44)"),
    ("598", "Uruguay (+598)"),
    ("998", "Uzbekistan (+998)"),
    ("58", "Venezuela (+58)"),
    ("84", "Vietnam (+84)"),
    ("967", "Yemen (+967)"),
    ("260", "Zambia (+260)"),
    ("263", "Zimbabwe (+263)"),
]


def country_code_field():
    """Create the searchable country-code choice field shared by user forms."""

    return forms.ChoiceField(
        choices=COUNTRY_CALLING_CODES,
        initial="255",
        required=False,
        widget=forms.Select(
            attrs={
                "data-searchable": "true",
                "data-search-placeholder": "Search country or code",
            }
        ),
    )


def split_phone_number(value):
    """Split a stored international number into country code and local digits."""

    digits = re.sub(r"\D", "", value or "")
    for code, _label in sorted(
        COUNTRY_CALLING_CODES,
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if digits.startswith(code) and len(digits) > len(code):
            return code, digits[len(code) :]
    return "255", digits.removeprefix("0")


def typed_phone_parts(value):
    """Split a number typed in one box, treating local numbers as Tanzanian."""

    value = (value or "").strip()
    if not value.startswith("+"):
        return "255", value
    code, local_number = split_phone_number(value)
    known = re.sub(r"\D", "", value).startswith(code)
    return code, local_number if known else ""


def normalize_phone_number(country_code, local_number):
    """Validate and return one canonical E.164-style phone number."""

    code = re.sub(r"\D", "", country_code or "255")
    local = re.sub(r"\D", "", local_number or "").lstrip("0")
    if local.startswith(code) and len(local) - len(code) >= 7:
        local = local[len(code) :]
    if not code or not local:
        raise forms.ValidationError("Enter a valid phone number.")

    combined = f"{code}{local}"
    if len(combined) < 8 or len(combined) > 15:
        raise forms.ValidationError(
            "Enter a valid international phone number with 8 to 15 digits."
        )
    return f"+{combined}"
