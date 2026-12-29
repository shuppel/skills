# Sign-in diagrams

Set `"profile": "auth"`. Number the messages with `step`, and give the two parties `"role": "idp"` and `"role": "sp"`, on a group or a card.

## The layout that works

Browser in the middle, stretched (`"span": [1, 3]`). The app and its stores on the left, the identity provider and its parts on the right, with both main cards stretched too. Every browser message is then a short straight line, stacked in order.

In SAML and in browser-based OIDC, the two parties pass messages **through the browser**. Don't draw a line from one to the other unless they really connect: the OIDC code-for-token call and the key fetch do.

## What the check asks for

- Steps run 1, 2, 3 with no gap or repeat. Lines outside the flow, such as audit logs, have no `step`.
- Every step has `Protocol` and `Carries`.
- Every step whose flow is `token` has `Receiver checks`: what the receiver verifies before it believes the message. If it checks nothing, say so.

Name the flow that carries credentials, assertions, codes or session cookies `token`, and make it red.

## Get these right

| Flow | Receiver must check |
|---|---|
| SAML response at the ACS | Signature, issuer, audience, recipient, time window, `InResponseTo`, and that the assertion was not used before |
| OIDC code at the callback | `state`, then exchange the code from the server, with PKCE |
| OIDC ID token | Signature against the published keys, `iss`, `aud`, `exp`, `nonce` |
| Session cookie | Random ID, `Secure`, `HttpOnly`, `SameSite`; looked up on every request |

- Say where one-time values are remembered. The store must refuse a second use straight away, so an eventually consistent cache is the wrong place.
- SAML says SP and IdP. OIDC says client (or relying party) and provider. Use the words of the protocol drawn.
- Show where the second factor and the policy decision happen. They are often a different part from the login page.
- Draw the signed-out path. Mention the shortcut for someone already signed in as a `note` on the step it skips.

## Product names

Look up the vendor's current docs for product names, endpoints and which plan includes a feature, and list them in `sources`. When someone asks for a flow on one vendor only, check that each part has a real product there. If one doesn't, say so on that card instead of stretching a name.
