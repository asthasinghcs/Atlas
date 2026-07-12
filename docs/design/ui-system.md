# UI System

## Purpose

The Atlas UI System defines the reusable rules, components, and interaction patterns used throughout the application.

Unlike the Product Identity and Visual Identity documents, which define why Atlas exists and how it should feel, this document defines how the interface is constructed.

Every page should be built from the principles and components described here to ensure consistency, maintainability, and a cohesive user experience.

---

# 1. UI Philosophy

Atlas should feel like an intelligence workspace rather than an admin dashboard.

The interface exists to support thinking, exploration, and decision making, not merely display information.

Design should encourage users to naturally move between evidence, entities, relationships, reports, and historical context.

The interface should resemble:

* An intelligence workstation
* A research notebook
* An editorial workspace
* Mission control for knowledge

The interface should avoid resembling:

* CRM software
* Generic SaaS dashboards
* Business intelligence dashboards
* Analytics portals

Information should always take precedence over decoration.

---

# 2. Layout System

Atlas uses a consistent application shell across every page.

Application Layout

* Sidebar
* Header
* Main Content Area

The Sidebar provides global navigation.

The Header provides page context and global actions.

The Main Content Area displays page-specific content.

Maximum content width should remain consistent across most pages to preserve readability.

The Knowledge Graph is the only primary view allowed to expand beyond the normal content width.

Layouts should prioritize whitespace, hierarchy, and scanability.

---

# 3. Navigation System

Atlas uses only two navigation levels.

Global Navigation

* Dashboard
* Entities
* Knowledge Graph
* Timeline
* Reports
* Search

Local Navigation

Each page owns its own controls without introducing additional navigation layers.

Navigation should always preserve context.

Users should naturally move between:

Document → Entity → Relationship → Timeline → Report

without feeling disconnected from previous discoveries.

---

# 4. Spacing System

Atlas follows a consistent spacing scale.

Spacing Tokens

* 8
* 16
* 24
* 32
* 48
* 64

Arbitrary spacing values should be avoided.

Consistent spacing improves readability, visual rhythm, and maintainability.

---

# 5. Typography System

Typography follows a strict hierarchy.

Levels

* Display
* Page Title
* Section Title
* Card Title
* Body
* Caption

Typography should emphasize clarity, readability, and efficient information scanning.

---

# 6. Surface System

Atlas primarily uses cards and panels to organize information.

Surface principles

* Soft borders
* Subtle elevation
* Moderate border radius
* Generous internal spacing

Cards should group related information without becoming visually heavy.

---

# 7. Color Usage

Colors communicate meaning rather than decoration.

Amethyst

* Intelligence
* Discovery
* Knowledge
* Reasoning

Teal

* Relationships
* Connections
* Knowledge Graph

Emerald

* Opportunities
* Positive Signals
* High Confidence

Amber

* Watchlists
* Emerging Trends
* Medium Confidence

Red

* Risks
* Contradictions
* Low Confidence

Neutral colors should dominate the interface.

Accent colors should attract attention only when necessary.

---

# 8. Motion System

Motion should communicate state rather than entertain.

Animations should remain subtle and complete within 200 milliseconds.

Animation should primarily support:

* Hover feedback
* Expand and collapse
* Navigation transitions
* Loading states
* Graph interactions

Motion should never distract from information.

---

# 9. Interaction Principles

Atlas follows several interaction principles.

* Progressive disclosure over information overload.
* Evidence before conclusions.
* Confidence should always be visible.
* Every interaction should preserve context.
* Every visualization should answer a question.
* Data should always remain the primary focus.

---

# 10. Component Inventory

Layout

* AppShell
* Sidebar
* Header

Foundation

* Card
* Panel
* Button
* Input
* SearchBar
* Badge

Dashboard

* StatsCard
* InsightCard
* ActivityFeed

Entity

* EntityCard
* EntityChip
* ConfidenceBadge

Knowledge Graph

* GraphToolbar
* NodeDetailsPanel

Timeline

* TimelineCard

Reports

* ReportCard

Shared States

* LoadingState
* EmptyState
* ErrorState

Every reusable component should be implemented once and reused throughout the application whenever possible.