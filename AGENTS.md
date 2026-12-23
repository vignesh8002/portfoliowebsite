# AGENTS.md — Portfolio Website

These instructions apply to AI coding agents working in this repository. Follow them before making changes.

## 1. Project mission

Build and maintain a polished, distinctive, production-ready personal portfolio website for an Engineering (ECE) student interested in electronics, embedded systems, software, and design.

The website should communicate technical ability through real projects, clear explanations, evidence, and thoughtful visual design. It must not feel like a generic portfolio template.

## 2. Start every task by understanding the project

Before editing anything:

1. Inspect the repository structure and identify the framework, build tool, package manager, styling system, and existing conventions.
2. Read package.json, relevant configuration files, and the components related to the requested change.
3. Check the current Git diff. Do not overwrite or discard existing user changes.
4. Run the existing app or relevant checks when practical to understand the current state.
5. Reuse the project's current stack. Do not introduce a new framework, dependency, or architecture without a clear need.

If a requirement is unclear, make the smallest sensible assumption and state it. Ask a concise question only when the ambiguity blocks safe or correct implementation.

## 3. Design direction

Aim for a premium, modern engineering portfolio with a restrained visual system.

- Prefer a dark, high-contrast foundation unless the existing project already establishes another direction.
- Suggested palette: deep charcoal/navy backgrounds, off-white text, muted slate secondary text, cyan or electric-blue accents, and a restrained lime accent for selected highlights.
- Use a consistent spacing scale, typography scale, border radius system, and container widths.
- Use strong typography and clear hierarchy. Avoid oversized text that harms usability.
- Use subtle borders, soft gradients, and restrained shadows. Avoid excessive glassmorphism, neon effects, glowing borders, and decorative clutter.
- Use whitespace intentionally. Every visual element should support content or navigation.
- Use a consistent icon family. Do not mix unrelated icon styles.
- Prefer real project photos, circuit images, diagrams, screenshots, and genuine profile photography when available. Do not invent project evidence or use unrelated stock imagery as if it were the user's work.
- Avoid generic filler copy, fake testimonials, fake client logos, fake statistics, and fabricated achievements.

## 4. Portfolio content and information architecture

Use these sections when appropriate to the existing design:

1. **Hero** — name, concise professional headline, short introduction, primary contact action, and a secondary projects/resume action.
2. **About** — authentic background, current studies, interests, and direction.
3. **Skills** — grouped by category, such as programming, electronics, embedded systems, software/tools, and design. Show only skills the user can reasonably claim.
4. **Featured projects** — problem, objective, role, technologies, implementation, results, challenges, and project status.
5. **Education** — degree, institution, and dates only when supplied and verified.
6. **Experience / achievements** — include only real information supplied by the user.
7. **Contact** — working email and verified professional/social links.

Content rules:

- Never invent a name, institution, grade, certification, project result, award, employment history, contact detail, or external profile URL.
- If information is missing, use a clearly marked editable placeholder or omit the field. Do not publish placeholder claims as facts.
- Describe projects accurately. Distinguish completed work, prototypes, experiments, and planned work.
- Write concise, specific copy. Prefer evidence and concrete technical details over buzzwords.
- Make every project card link to a useful detail view, repository, demo, or project section when one exists.

## 5. Responsive and accessible implementation

- Build mobile-first and verify small, medium, and large viewport layouts.
- Prevent horizontal overflow, clipped content, overlapping navigation, and unreadably small text.
- Use semantic HTML elements and a logical heading hierarchy.
- Ensure all interactive controls are keyboard accessible and have visible focus states.
- Provide accessible names for icon-only buttons and meaningful alternative text for informative images.
- Maintain sufficient text/background contrast.
- Do not communicate meaning through color alone.
- Respect prefers-reduced-motion.
- Use appropriate form labels, validation messages, and clear success/error states.
- Make touch targets comfortably usable on mobile.

## 6. Interaction and motion

- Every visible button, link, menu, filter, and form control must work as expected.
- Use motion to clarify state changes or add polish, not to distract.
- Keep transitions smooth and brief. Avoid excessive scroll hijacking, cursor effects, parallax, and animations that delay access to content.
- Ensure navigation works with keyboard, touch, and pointer input.
- Do not add fake loading states or controls that do nothing.
- If an external link opens a new tab, use safe link attributes.

## 7. Code quality

- Follow the existing language, framework, file naming, and component conventions.
- Build reusable components when they reduce duplication or improve consistency. Do not over-abstract simple UI.
- Keep components focused and readable.
- Separate content/data from presentation when that improves maintainability.
- Use clear names and small functions.
- Avoid unnecessary dependencies, duplicated styles, giant components, and unexplained magic values.
- Do not suppress TypeScript, lint, or compiler errors with broad casts or disables merely to make checks pass.
- Handle loading, empty, error, and success states where relevant.
- Keep secrets, private keys, tokens, and credentials out of source control and client-side code.
- Never expose private environment variables in browser bundles.

## 8. Performance and SEO

- Optimize images and use responsive image sizes where supported.
- Prefer modern image formats when the project supports them.
- Lazy-load below-the-fold media where appropriate; do not lazy-load the primary hero image if it harms perceived loading.
- Avoid unnecessary client-side JavaScript and heavy animation libraries.
- Set a meaningful page title, meta description, canonical URL when known, and social sharing metadata.
- Use descriptive URLs and meaningful link text.
- Add a favicon and social preview image only when valid assets are available.
- Ensure the site remains usable on slower connections and lower-powered mobile devices.

## 9. Dependencies and tooling

- Use the package manager indicated by the lockfile. Do not create a second lockfile.
- Before adding a dependency, check whether the existing stack already provides the needed capability.
- Prefer stable, maintained packages with a clear benefit.
- Do not upgrade unrelated dependencies as part of a feature task.
- Never claim a command passed unless it was actually run and its result was checked.

## 10. Verification before finishing

After changes:

1. Run the relevant formatter and linter if configured.
2. Run type checks if the project uses TypeScript or another typed language.
3. Run relevant tests.
4. Run a production build when practical.
5. Inspect the changed pages at mobile and desktop sizes when browser tooling is available.
6. Check the browser console for errors when possible.
7. Review the final diff for accidental changes, broken links, placeholder content, and accessibility regressions.

If a check cannot be run, say which check was skipped and why. Fix issues introduced by your changes before declaring the task complete.

## 11. Working style for the agent

- Make practical progress instead of only describing what could be done.
- For substantial tasks, briefly outline the approach, then implement it.
- Preserve working functionality unless the user explicitly asks to replace it.
- Prefer complete, integrated solutions over isolated snippets.
- Do not rewrite the whole application when a targeted change is sufficient.
- Explain important design or technical trade-offs briefly.
- At completion, summarize what changed, list checks actually run, and mention any remaining user action or known limitation.

## 12. Definition of done

A task is complete only when:

- The requested behavior or design is implemented.
- The result fits the existing project architecture and design system.
- The layout works responsively.
- Accessibility and interaction basics are covered.
- No unrelated user work has been overwritten.
- Relevant checks have been run, or skipped checks are clearly disclosed.
- No fabricated portfolio information or nonfunctional UI has been introduced.
