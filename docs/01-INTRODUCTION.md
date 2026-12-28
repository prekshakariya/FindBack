# 1. Introduction

## 1.1 Background

People regularly lose wallets, phones, documents, keys and bags on campuses and in busy city areas. Reports are usually scattered across notice boards, message groups and security desks, so the person who lost an item and the person who found it may never meet. Even when they do, the finder has no reliable way to tell the real owner from someone who only saw the post.

## 1.2 Purpose

FindBack gives both sides one place to report items. It ranks possible matches automatically and checks private knowledge before the two people can talk.

## 1.3 System Overview

FindBack is a web application with a Flask backend and a MySQL database.

| User | What they do |
|---|---|
| Guest | Sees recent found items, registers and logs in |
| Owner | Reports a lost item, verifies ownership, confirms recovery |
| Finder | Reports a found item, arranges the handover, earns trust points |
| Administrator | Reviews failed verifications and monitors the system |

## 1.4 Intended Audience

This report is written for project evaluators, the project guide, and developers who will maintain or extend FindBack.

## 1.5 Organisation of this Document

| Section | Content |
|---|---|
| 2 | Problem, objectives and scope |
| 3 | Project profile |
| 4 | Tools, technology and deployment |
| 5 | Feasibility study |
| 6 | Modules, API and matching engine |
| 7 | Features and security |
| 8 | Users and permissions |
| 9 | Architecture and design decisions |
| 10 | UML diagrams |
| 11 | Database design |
| 12 | Screen design |
| 13 | MIS reports |
| 14 | Conclusion and future scope |
