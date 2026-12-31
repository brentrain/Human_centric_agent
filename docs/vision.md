# Human Centric Agent — product vision

**Status: preliminary.** This document describes the intended experience and assumptions to test.

## The problem

A routine errand can involve remembering preferences, finding information across accounts, comparing options, and checking whether a request went through. People often repeat that work for someone they support. The cost is especially high when an interface is inaccessible or a mistake is hard to undo.

Human Centric Agent (HCA) should let a person describe an outcome in everyday language, delegate the work they choose, and understand what happened. The person should be able to finish the task themselves, change their mind, or ask a trusted person for help.

## What that looks like

Someone asks for five dinners using food already at home. HCA proposes meals, flags uncertain pantry quantities, and prepares an editable list. The person can stop there, take the list to a shop, or ask for a priced basket. Connecting a store account and approving an order are separate choices. If the store changes a substitution or the total, HCA asks again before placing the order.

## Product commitments to test

- **Control.** The person chooses the goal, the limits, and who can help. Silence, a past purchase, or a recommendation from a service cannot grant authority.
- **Privacy and independence.** Keep personal information and routine work local wherever practical. Limit sharing to the task. Let people use individual capabilities, leave with their work, and continue without a particular service.
- **Accessibility.** Make review, correction, refusal, and recovery as accessible as making a request. Offer alternatives to voice, vision, precise gestures, and rapid responses.
- **Accountability.** Explain which information shaped a proposal, who authorized an action, and what a service actually confirmed. Make uncertainty visible.
- **Care.** Support everyday coordination and human relationships. Follow the README's boundaries around clinical judgment and emergency response.

## Assumptions to validate

- **A1.** Preparing a useful draft can save time even when the person completes the final step elsewhere.
- **A2.** A short, concrete review can reduce mistakes without shifting the original administrative burden into a series of prompts.
- **A3.** People can express different boundaries for different helpers, accounts, and tasks if the consequences are clear.
- **A4.** Local work and portable records can preserve useful service when a connection fails or a provider changes.

## Evidence of progress

Compare a task with the person's usual process. Measure active time, repeated entries, corrections, and the effort of resuming after an interruption. Ask the person to explain what was shared, what is pending, and how to stop it. Observe whether they can do so with their preferred access method. Treat unauthorized actions, hidden disclosure, and loss of control as failures even when a task finishes faster.

See [use cases](use-cases.md), [preliminary requirements](requirements.md), [open questions](open-questions.md), and the [roadmap](roadmap.md).
