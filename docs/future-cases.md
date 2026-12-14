# Future cases

Five situations loci does not handle yet but must be able to, without changing its records. None is predefined here: no catalog names, no code. This page shows how each would fit, so the decisions made now leave room for them. The decisions it relies on are 5, 5a, 5b, 9a and 9b in [decisions.md](decisions.md), and the [later additions](decisions.md#later-additions) listed there.

The examples use Ann, the user, and people she knows. The names are illustrations.

The pattern across all five: **meaning in a place** (attributes, states) is loci's to resolve; **who may do what** (policy, membership, transactions) is the host's to decide, by asking loci what applies.

## 1. Private: local processing only

Ann keeps her medical papers in a context whose attribute says they must never leave her device.

- **In loci:** a policy attribute on the context, say `processing: local`, inherited by everything inside it.
- **In the host:** before sending a thing to any remote service, its gate asks loci for the thing's effective attributes and refuses.
- **What it adds later:** policy cannot use nearest-wins. A child context or a placement override could loosen a private parent, and a thing in two contexts could get two answers. The catalog's combination rule (`strictest`) settles both: down the tree and across placements, the strictest value wins.
- **Fails closed:** a thing with no placement, or no value for the key, counts as the strictest value.

## 2. Remote processing allowed

Ann's recipes may be sent to an external service to extract ingredients.

- **In loci:** the same key with a looser value, `processing: remote`.
- Under the strictest rule, a thing is processed remotely only if every place it is in allows it. A recipe that is also in the private context stays local.
- Nothing beyond case 1.

## 3. Viewed by invited people

Ann lets her accountant see her tax-year context.

- **In loci, later:** a grant on that place: this person may view it and everything below it. Grants resolve down the tree the same way context attributes do, so they reuse the walk loci already has.
- **In the host:** invitations, identities, and whether the accountant may open the documents themselves (the binding answers **unavailable** where not).
- Viewing changes nothing in Ann's arrangement. If the accountant opens a receipt, that use is logged in Ann's scope with the accountant as the actor.

## 4. Collected with others

Ann joins a community recording monarch butterfly sightings.

- **In loci:** the community is its own scope with a shared context ("Monarch sightings 2027"). Ann's photo stays in her own storage. In the community's scope it becomes a thing pointing at her photo, placed in the shared context. When and where the butterfly was seen are attributes of the placement; a `location` place is only about where a thing is kept, never where something was observed.
- **Who did what:** every usage row records its actor, so the community can see who added or viewed each sighting.
- **Leaving:** if Ann leaves, her placements end and her photos become **unavailable** through the binding. The community's history, with its frozen snapshots, stays intact.
- **What it adds later:** usage statistics per member, and reads across scopes, so Ann can see her own photo's placements and the community's together.

## 5. Transacted: a loan

Ann borrows a ski helmet from her friend Carl.

- **The loan is the host's record:** its parties, due date and return. It is not a placement.
- **Each scope tells its side:**
  - In Carl's scope, the helmet stays placed in his gear closet, its state moved to `lent`.
  - In Ann's scope, a thing pointing at Carl's helmet (the same `ref_kind` and `ref_id`) is placed in her hall closet with state `borrowed`, and in her "Ski trip" context.
- **One unit of work:** the host opens one, and both scopes change together or not at all. Both usage rows carry the loan as their `cause_ref`.
- **Ownership and custody:** Carl owns the holding (the host's fact). Where it is, as each person keeps track, is placements. The one-location rule holds within each scope.

## What stays out of loci

Enforcing policy, membership and invitations, transactions, and the resources themselves. loci answers: what applies to this thing, where is it, and who has used it.
