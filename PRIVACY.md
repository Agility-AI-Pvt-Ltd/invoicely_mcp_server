# Invoicely Claude Connector Privacy Policy

Effective date: May 22, 2026

## Overview

The Invoicely Claude Connector lets authorized Invoicely users connect Claude to
their Invoicely account through OAuth 2.0. The connector processes data only to
authenticate the user and perform requested invoice, customer, payment,
recurring invoice, product, report, and system-health operations.

## Data We Collect

During connection and use, the connector may process OAuth client registration
data, authorization codes, access tokens, refresh tokens, user identifiers,
organization identifiers, email addresses, backend access tokens, tool
parameters, and tool responses returned by Invoicely.

## How We Use Data

Data is used to authenticate requests, enforce organization-scoped access, call
Invoicely backend APIs, return requested results to Claude, maintain OAuth
sessions, troubleshoot service reliability, and protect the service from
unauthorized use.

## Retention

Pending authorization requests and authorization codes expire after 10 minutes.
MCP access tokens expire after 1 hour. Refresh tokens expire after 30 days unless
revoked earlier. OAuth client registration records are retained while the
connector remains connected. Operational logs, if present in the hosting
platform, are retained according to the hosting provider's configured retention
period.

## Third-Party Sharing

The connector shares data with Anthropic/Claude as necessary to operate the
connector, with the Invoicely backend to complete requested actions, and with
infrastructure providers such as Render and Neon/Postgres for hosting and
durable OAuth storage. We do not sell connector data.

## Security

The connector uses OAuth 2.0, bearer-token validation, short-lived authorization
codes, expiring access tokens, and organization-scoped backend access.
Production deployments store OAuth state in Postgres.

## User Controls

Users can disconnect the connector from Claude. Disconnecting revokes Claude's
access to the connector. Users may also regenerate Invoicely access codes from
the Invoicely application.

## Contact

For privacy questions, contact the Invoicely support or administrator contact
listed in your Invoicely application or connector submission.
