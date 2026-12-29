# Boundary diagrams

Set `"profile": "boundary"`. One group has `"kind": "boundary"`: the red line. Everything inside is assessed. Everything outside is a person, the customer's own system, or a third party that has to be explained.

## Decide what is inside

Take each part in turn: does it handle the protected data, or could it affect that data's confidentiality, integrity or availability? If yes, it goes inside. Log stores, scanners, backups, admin gateways and deploy tools are the ones people forget.

The cloud you run on goes in an `outer` group around the boundary. Third parties sit outside with `"kind": "external"`.

## What the check asks for

| Item | Must say |
|---|---|
| Every line | `Data`, `Protocol`, `Port`, `Encryption` |
| A line that crosses the boundary | also `Auth` |
| A card inside | `Security category` |
| A card of kind `external` | `Certification`, `Usage`, `Justification` |
| An `external` card whose `Certification` starts with "Not" | also `Mitigation` |

Give people a card too, one for each kind of access, with how they sign in and which second factor they use. Admins and users should not share a way in; if they do, show it.

## FedRAMP

The words and rules changed in 2026. Checked December 2026; **check fedramp.gov again before a real submission.**

- The Consolidated Rules for 2026 replaced the authorization boundary with the **Minimum Assessment Scope**, for both Rev 5 and 20x. Label the red line with that name.
- `MAS-CSO-IIR`: identify every information resource likely to handle federal customer data, or to affect its confidentiality, integrity or availability.
- `MAS-CSO-FLO`: document and explain the information flows and security category of all of them. That is the table of every line and the `Security category` key.
- `MAS-CSO-TPR`: for third-party resources, document the usage, the reason and the mitigations. That is what the check asks of `external` cards.
- Certifications come in Classes A to D. B, C and D roughly follow Low, Moderate and High, but a class is not a security rating.
- Assessors report that a boundary diagram is no longer explicitly required. It is still the quickest way to agree on the scope, and the older guidance's habits still help: a red border, a legend, every way in and out, and anything uncertified flagged.
- "FIPS" describes a validated cryptographic module, not a protocol. Name the module and its certificate, or leave a `?`.

This is a drawing aid, not compliance advice. Say so if the person seems about to submit it as is.
