// Development only: the gallery's email parts (EmailDraft, ContactButtons), drawn with the service's own answers of
// November 28, 2026 (Daniel Reyes, Week 1 to Week 3 added; Oldwick Mutual as Tom Becker): `contact` and
// `contact_actions` of /api/accounts/<id>. Written by scratch5/ui-email/make_email_fixtures.py; not built.
import type { ContactPart, ContactPerson } from "../EmailDraft";

export const ABC: { contact: ContactPart; people: ContactPerson[] } = {
  "contact": {
    "button": {
      "label": "Email Elena Voss",
      "person": "P-01216"
    },
    "invite": null,
    "note": "",
    "problem": ""
  },
  "people": [
    {
      "id": "P-01216",
      "name": "Elena Voss",
      "role": "CFO",
      "email": "elena.voss@abccorp.example",
      "note": "",
      "step": true,
      "choice": "Elena Voss, CFO",
      "actions": [
        {
          "kind": "email",
          "label": "Email Elena Voss",
          "title": "Email to Elena Voss",
          "draft": {
            "to": "elena.voss@abccorp.example",
            "subject": "ABC Corp: the engagement letter to sign",
            "body": "Dear Elena,\n\nWe were glad to hear on November 27, 2026 that ABC Corp would like to go ahead.\n\nI attach the engagement letter for signature. If you would like to go through any part of it first, I would be happy to.\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": "Attach the engagement letter in your email app before you send it."
        }
      ]
    },
    {
      "id": "P-01218",
      "name": "Farah Eze",
      "role": "Controller",
      "email": "farah.eze@abccorp.example",
      "note": "",
      "step": false,
      "choice": "Farah Eze, Controller",
      "actions": [
        {
          "kind": "email",
          "label": "Email Farah Eze",
          "title": "Email to Farah Eze",
          "draft": {
            "to": "farah.eze@abccorp.example",
            "subject": "ABC Corp: the engagement letter to sign",
            "body": "Dear Farah,\n\nWe were glad to hear on November 27, 2026 that ABC Corp would like to go ahead.\n\nI attach the engagement letter for signature. If you would like to go through any part of it first, I would be happy to.\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": "Attach the engagement letter in your email app before you send it."
        }
      ]
    },
    {
      "id": "P-01222",
      "name": "Ingrid Greene",
      "role": "Chief Accounting Officer",
      "email": "ingrid.greene@abccorp.example",
      "note": "",
      "step": false,
      "choice": "Ingrid Greene, Chief Accounting Officer",
      "actions": [
        {
          "kind": "email",
          "label": "Email Ingrid Greene",
          "title": "Email to Ingrid Greene",
          "draft": {
            "to": "ingrid.greene@abccorp.example",
            "subject": "ABC Corp: the engagement letter to sign",
            "body": "Dear Ingrid,\n\nWe were glad to hear on November 27, 2026 that ABC Corp would like to go ahead.\n\nI attach the engagement letter for signature. If you would like to go through any part of it first, I would be happy to.\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": "Attach the engagement letter in your email app before you send it."
        }
      ]
    },
    {
      "id": "P-01224",
      "name": "Jamal Haddad",
      "role": "CEO",
      "email": "jamal.haddad@abccorp.example",
      "note": "",
      "step": false,
      "choice": "Jamal Haddad, CEO",
      "actions": [
        {
          "kind": "email",
          "label": "Email Jamal Haddad",
          "title": "Email to Jamal Haddad",
          "draft": {
            "to": "jamal.haddad@abccorp.example",
            "subject": "ABC Corp: the engagement letter to sign",
            "body": "Dear Jamal,\n\nWe were glad to hear on November 27, 2026 that ABC Corp would like to go ahead.\n\nI attach the engagement letter for signature. If you would like to go through any part of it first, I would be happy to.\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": "Attach the engagement letter in your email app before you send it."
        }
      ]
    },
    {
      "id": "P-01215",
      "name": "Jordan Hale",
      "role": "General Counsel",
      "email": "jordan.hale@abccorp.example",
      "note": "",
      "step": false,
      "choice": "Jordan Hale, General Counsel",
      "actions": [
        {
          "kind": "email",
          "label": "Email Jordan Hale",
          "title": "Email to Jordan Hale",
          "draft": {
            "to": "jordan.hale@abccorp.example",
            "subject": "ABC Corp: the engagement letter to sign",
            "body": "Dear Jordan,\n\nWe were glad to hear on November 27, 2026 that ABC Corp would like to go ahead.\n\nI attach the engagement letter for signature. If you would like to go through any part of it first, I would be happy to.\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": "Attach the engagement letter in your email app before you send it."
        }
      ]
    },
    {
      "id": "P-01226",
      "name": "Keiko Ito",
      "role": "Chair, Audit Committee",
      "email": "keiko.ito@abccorp.example",
      "note": "",
      "step": false,
      "choice": "Keiko Ito, Chair, Audit Committee",
      "actions": [
        {
          "kind": "email",
          "label": "Email Keiko Ito",
          "title": "Email to Keiko Ito",
          "draft": {
            "to": "keiko.ito@abccorp.example",
            "subject": "ABC Corp: the engagement letter to sign",
            "body": "Dear Keiko,\n\nWe were glad to hear on November 27, 2026 that ABC Corp would like to go ahead.\n\nI attach the engagement letter for signature. If you would like to go through any part of it first, I would be happy to.\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": "Attach the engagement letter in your email app before you send it."
        }
      ]
    },
    {
      "id": "P-01220",
      "name": "Owen Fischer",
      "role": "VP Finance",
      "email": "owen.fischer@abccorp.example",
      "note": "",
      "step": false,
      "choice": "Owen Fischer, VP Finance",
      "actions": [
        {
          "kind": "email",
          "label": "Email Owen Fischer",
          "title": "Email to Owen Fischer",
          "draft": {
            "to": "owen.fischer@abccorp.example",
            "subject": "ABC Corp: the engagement letter to sign",
            "body": "Dear Owen,\n\nWe were glad to hear on November 27, 2026 that ABC Corp would like to go ahead.\n\nI attach the engagement letter for signature. If you would like to go through any part of it first, I would be happy to.\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": "Attach the engagement letter in your email app before you send it."
        }
      ]
    }
  ]
};
export const NIMBLE: { contact: ContactPart; people: ContactPerson[] } = {
  "contact": {
    "button": {
      "label": "Email Grace Fischer",
      "person": "P-01585"
    },
    "invite": {
      "kind": "invite",
      "label": "Invite Grace Fischer to a meeting",
      "href": "/api/accounts/ACC-021/invite.ics?person=P-01585&review=2026-11-30"
    },
    "note": "",
    "problem": ""
  },
  "people": [
    {
      "id": "P-01585",
      "name": "Grace Fischer",
      "role": "CFO",
      "email": "grace.fischer@nimblepathsoftware.example",
      "note": "",
      "step": true,
      "choice": "Grace Fischer, CFO",
      "actions": [
        {
          "kind": "email",
          "label": "Email Grace Fischer",
          "title": "Email to Grace Fischer",
          "draft": {
            "to": "grace.fischer@nimblepathsoftware.example",
            "subject": "Nimblepath Software: our next conversation",
            "body": "Dear Grace,\n\nFollowing our meeting with your team on November 12, 2026, I would like to keep the conversation going. Could we book a short meeting to talk through what we have heard and the next steps?\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": ""
        },
        {
          "kind": "invite",
          "label": "Invite Grace Fischer to a meeting",
          "href": "/api/accounts/ACC-021/invite.ics?person=P-01585&review=2026-11-30"
        }
      ]
    },
    {
      "id": "P-01593",
      "name": "Amara Jensen",
      "role": "Chief Accounting Officer",
      "email": "amara.jensen@nimblepathsoftware.example",
      "note": "",
      "step": false,
      "choice": "Amara Jensen, Chief Accounting Officer",
      "actions": [
        {
          "kind": "email",
          "label": "Email Amara Jensen",
          "title": "Email to Amara Jensen",
          "draft": {
            "to": "amara.jensen@nimblepathsoftware.example",
            "subject": "Nimblepath Software: our next conversation",
            "body": "Dear Amara,\n\nFollowing our meeting with your team on November 12, 2026, I would like to keep the conversation going. Could we book a short meeting to talk through what we have heard and the next steps?\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": ""
        },
        {
          "kind": "invite",
          "label": "Invite Amara Jensen to a meeting",
          "href": "/api/accounts/ACC-021/invite.ics?person=P-01593&review=2026-11-30"
        }
      ]
    },
    {
      "id": "P-01597",
      "name": "Bianca Lambert",
      "role": "Chair, Audit Committee",
      "email": "bianca.lambert@nimblepathsoftware.example",
      "note": "",
      "step": false,
      "choice": "Bianca Lambert, Chair, Audit Committee",
      "actions": [
        {
          "kind": "email",
          "label": "Email Bianca Lambert",
          "title": "Email to Bianca Lambert",
          "draft": {
            "to": "bianca.lambert@nimblepathsoftware.example",
            "subject": "Nimblepath Software: our next conversation",
            "body": "Dear Bianca,\n\nFollowing our meeting with your team on November 12, 2026, I would like to keep the conversation going. Could we book a short meeting to talk through what we have heard and the next steps?\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": ""
        },
        {
          "kind": "invite",
          "label": "Invite Bianca Lambert to a meeting",
          "href": "/api/accounts/ACC-021/invite.ics?person=P-01597&review=2026-11-30"
        }
      ]
    },
    {
      "id": "P-01587",
      "name": "Hugh Greene",
      "role": "General Counsel",
      "email": "hugh.greene@nimblepathsoftware.example",
      "note": "",
      "step": false,
      "choice": "Hugh Greene, General Counsel",
      "actions": [
        {
          "kind": "email",
          "label": "Email Hugh Greene",
          "title": "Email to Hugh Greene",
          "draft": {
            "to": "hugh.greene@nimblepathsoftware.example",
            "subject": "Nimblepath Software: our next conversation",
            "body": "Dear Hugh,\n\nFollowing our meeting with your team on November 12, 2026, I would like to keep the conversation going. Could we book a short meeting to talk through what we have heard and the next steps?\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": ""
        },
        {
          "kind": "invite",
          "label": "Invite Hugh Greene to a meeting",
          "href": "/api/accounts/ACC-021/invite.ics?person=P-01587&review=2026-11-30"
        }
      ]
    },
    {
      "id": "P-01589",
      "name": "Leah Haddad",
      "role": "Controller",
      "email": "leah.haddad@nimblepathsoftware.example",
      "note": "",
      "step": false,
      "choice": "Leah Haddad, Controller",
      "actions": [
        {
          "kind": "email",
          "label": "Email Leah Haddad",
          "title": "Email to Leah Haddad",
          "draft": {
            "to": "leah.haddad@nimblepathsoftware.example",
            "subject": "Nimblepath Software: our next conversation",
            "body": "Dear Leah,\n\nFollowing our meeting with your team on November 12, 2026, I would like to keep the conversation going. Could we book a short meeting to talk through what we have heard and the next steps?\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": ""
        },
        {
          "kind": "invite",
          "label": "Invite Leah Haddad to a meeting",
          "href": "/api/accounts/ACC-021/invite.ics?person=P-01589&review=2026-11-30"
        }
      ]
    },
    {
      "id": "P-01591",
      "name": "Peter Ito",
      "role": "VP Finance",
      "email": "peter.ito@nimblepathsoftware.example",
      "note": "",
      "step": false,
      "choice": "Peter Ito, VP Finance",
      "actions": [
        {
          "kind": "email",
          "label": "Email Peter Ito",
          "title": "Email to Peter Ito",
          "draft": {
            "to": "peter.ito@nimblepathsoftware.example",
            "subject": "Nimblepath Software: our next conversation",
            "body": "Dear Peter,\n\nFollowing our meeting with your team on November 12, 2026, I would like to keep the conversation going. Could we book a short meeting to talk through what we have heard and the next steps?\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": ""
        },
        {
          "kind": "invite",
          "label": "Invite Peter Ito to a meeting",
          "href": "/api/accounts/ACC-021/invite.ics?person=P-01591&review=2026-11-30"
        }
      ]
    },
    {
      "id": "P-01595",
      "name": "Seth Kowalski",
      "role": "CEO",
      "email": "seth.kowalski@nimblepathsoftware.example",
      "note": "",
      "step": false,
      "choice": "Seth Kowalski, CEO",
      "actions": [
        {
          "kind": "email",
          "label": "Email Seth Kowalski",
          "title": "Email to Seth Kowalski",
          "draft": {
            "to": "seth.kowalski@nimblepathsoftware.example",
            "subject": "Nimblepath Software: our next conversation",
            "body": "Dear Seth,\n\nFollowing our meeting with your team on November 12, 2026, I would like to keep the conversation going. Could we book a short meeting to talk through what we have heard and the next steps?\n\nKind regards,\nDaniel Reyes\nCalder Hollis"
          },
          "to_label": "To",
          "subject_label": "Subject",
          "body_label": "The email",
          "open_label": "Open in my email",
          "copy_label": "Copy the email",
          "copied": "Copied.",
          "copy_failed": "This browser did not let the page copy. Select the email and copy it yourself.",
          "close_label": "Close",
          "line": "Nothing is sent from here: your own email app sends it.",
          "remember": ""
        },
        {
          "kind": "invite",
          "label": "Invite Seth Kowalski to a meeting",
          "href": "/api/accounts/ACC-021/invite.ics?person=P-01595&review=2026-11-30"
        }
      ]
    }
  ]
};
export const EARLIER: ContactPart = {
  "button": null,
  "invite": null,
  "note": "Emails are written on the last review date, November 30, 2026.",
  "problem": ""
};
export const OLDWICK: ContactPerson[] = [
  {
    "id": "P-01492",
    "name": "Priya Shah",
    "role": "CFO",
    "email": "",
    "note": "Left the company on April 26, 2024.",
    "step": false,
    "choice": "Priya Shah, CFO",
    "actions": []
  }
];
export const PROBLEM = "The settings file config/emails.yaml has no key 'A5' under steps. Put the file back as it was (git checkout config/emails.yaml) and start again.";
