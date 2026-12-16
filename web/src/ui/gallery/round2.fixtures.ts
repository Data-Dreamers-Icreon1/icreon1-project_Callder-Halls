// Development only: the gallery's round-two parts (BRIEF8), drawn with the service's own answers of
// November 28, 2026 (Daniel Reyes, Week 1 to Week 3 added): Today (`/api/monday`), ABC Corp (`/api/accounts/ACC-001`
// and its proof) and each company's `stage_strip`. Written by scratch5/ui-f/tools/make_fixtures2.py; not built.
import type { LineCompany } from "../LineRow";
import type { CubeGroup } from "../CubeStrip";
import type { StageStep } from "../Figure";
import type { MarkKind } from "../Icons";

export interface WeekStrip { review_short: string; strip: { label: string; groups: CubeGroup[]; moved: string[] } }
export const STRIPS: WeekStrip[] = [
  {
    "review_short": "May 12, 2025",
    "strip": {
      "label": "30 companies: 4 push, 2 verify, 2 revive, 22 hold",
      "groups": [
        {
          "kind": "push",
          "word": "4 to push",
          "ids": [
            "ACC-025",
            "ACC-029",
            "ACC-093",
            "ACC-045"
          ]
        },
        {
          "kind": "find",
          "word": "2 to verify",
          "ids": [
            "ACC-009",
            "ACC-077"
          ]
        },
        {
          "kind": "last_call",
          "word": "2 to revive",
          "ids": [
            "ACC-073",
            "ACC-069"
          ]
        },
        {
          "kind": "rest",
          "word": "22 to hold",
          "ids": [
            "ACC-001",
            "ACC-085",
            "ACC-089",
            "ACC-081",
            "ACC-017",
            "ACC-013",
            "ACC-041",
            "ACC-005",
            "ACC-021",
            "ACC-037",
            "ACC-109",
            "ACC-113",
            "ACC-105",
            "ACC-033",
            "ACC-097",
            "ACC-101",
            "ACC-117",
            "ACC-061",
            "ACC-065",
            "ACC-057",
            "ACC-049",
            "ACC-053"
          ]
        }
      ],
      "moved": []
    }
  },
  {
    "review_short": "Nov 11, 2025",
    "strip": {
      "label": "30 companies: 2 act, 1 push, 2 verify, 2 revive, 23 hold",
      "groups": [
        {
          "kind": "act",
          "word": "2 to act",
          "ids": [
            "ACC-061",
            "ACC-053"
          ]
        },
        {
          "kind": "push",
          "word": "1 to push",
          "ids": [
            "ACC-001"
          ]
        },
        {
          "kind": "find",
          "word": "2 to verify",
          "ids": [
            "ACC-077",
            "ACC-045"
          ]
        },
        {
          "kind": "last_call",
          "word": "2 to revive",
          "ids": [
            "ACC-073",
            "ACC-069"
          ]
        },
        {
          "kind": "rest",
          "word": "23 to hold",
          "ids": [
            "ACC-085",
            "ACC-089",
            "ACC-081",
            "ACC-017",
            "ACC-009",
            "ACC-013",
            "ACC-041",
            "ACC-005",
            "ACC-021",
            "ACC-029",
            "ACC-025",
            "ACC-037",
            "ACC-109",
            "ACC-113",
            "ACC-105",
            "ACC-033",
            "ACC-097",
            "ACC-101",
            "ACC-093",
            "ACC-117",
            "ACC-065",
            "ACC-057",
            "ACC-049"
          ]
        }
      ],
      "moved": [
        "ACC-061",
        "ACC-053",
        "ACC-001",
        "ACC-045",
        "ACC-009",
        "ACC-029",
        "ACC-025",
        "ACC-093"
      ]
    }
  },
  {
    "review_short": "May 12, 2026",
    "strip": {
      "label": "30 companies: 2 push, 4 verify, 2 revive, 22 hold",
      "groups": [
        {
          "kind": "push",
          "word": "2 to push",
          "ids": [
            "ACC-013",
            "ACC-005"
          ]
        },
        {
          "kind": "find",
          "word": "4 to verify",
          "ids": [
            "ACC-077",
            "ACC-061",
            "ACC-045",
            "ACC-001"
          ]
        },
        {
          "kind": "last_call",
          "word": "2 to revive",
          "ids": [
            "ACC-073",
            "ACC-069"
          ]
        },
        {
          "kind": "rest",
          "word": "22 to hold",
          "ids": [
            "ACC-085",
            "ACC-089",
            "ACC-081",
            "ACC-017",
            "ACC-009",
            "ACC-041",
            "ACC-021",
            "ACC-029",
            "ACC-025",
            "ACC-037",
            "ACC-109",
            "ACC-113",
            "ACC-105",
            "ACC-033",
            "ACC-097",
            "ACC-101",
            "ACC-093",
            "ACC-117",
            "ACC-065",
            "ACC-057",
            "ACC-049",
            "ACC-053"
          ]
        }
      ],
      "moved": [
        "ACC-013",
        "ACC-005",
        "ACC-061",
        "ACC-001",
        "ACC-053"
      ]
    }
  },
  {
    "review_short": "Nov 11, 2026",
    "strip": {
      "label": "30 companies: 1 act, 5 verify, 3 revive, 21 hold",
      "groups": [
        {
          "kind": "act",
          "word": "1 to act",
          "ids": [
            "ACC-001"
          ]
        },
        {
          "kind": "find",
          "word": "5 to verify",
          "ids": [
            "ACC-077",
            "ACC-061",
            "ACC-045",
            "ACC-005",
            "ACC-021"
          ]
        },
        {
          "kind": "last_call",
          "word": "3 to revive",
          "ids": [
            "ACC-013",
            "ACC-073",
            "ACC-069"
          ]
        },
        {
          "kind": "rest",
          "word": "21 to hold",
          "ids": [
            "ACC-085",
            "ACC-089",
            "ACC-081",
            "ACC-017",
            "ACC-009",
            "ACC-041",
            "ACC-029",
            "ACC-025",
            "ACC-037",
            "ACC-109",
            "ACC-113",
            "ACC-105",
            "ACC-033",
            "ACC-097",
            "ACC-101",
            "ACC-093",
            "ACC-117",
            "ACC-065",
            "ACC-057",
            "ACC-049",
            "ACC-053"
          ]
        }
      ],
      "moved": [
        "ACC-001",
        "ACC-005",
        "ACC-021",
        "ACC-013"
      ]
    }
  },
  {
    "review_short": "Nov 16, 2026",
    "strip": {
      "label": "30 companies: 1 act, 1 push, 4 verify, 3 revive, 21 hold",
      "groups": [
        {
          "kind": "act",
          "word": "1 to act",
          "ids": [
            "ACC-001"
          ]
        },
        {
          "kind": "push",
          "word": "1 to push",
          "ids": [
            "ACC-021"
          ]
        },
        {
          "kind": "find",
          "word": "4 to verify",
          "ids": [
            "ACC-077",
            "ACC-061",
            "ACC-045",
            "ACC-005"
          ]
        },
        {
          "kind": "last_call",
          "word": "3 to revive",
          "ids": [
            "ACC-013",
            "ACC-073",
            "ACC-069"
          ]
        },
        {
          "kind": "rest",
          "word": "21 to hold",
          "ids": [
            "ACC-085",
            "ACC-089",
            "ACC-081",
            "ACC-017",
            "ACC-009",
            "ACC-041",
            "ACC-029",
            "ACC-025",
            "ACC-037",
            "ACC-109",
            "ACC-113",
            "ACC-105",
            "ACC-033",
            "ACC-097",
            "ACC-101",
            "ACC-093",
            "ACC-117",
            "ACC-065",
            "ACC-057",
            "ACC-049",
            "ACC-053"
          ]
        }
      ],
      "moved": [
        "ACC-021"
      ]
    }
  },
  {
    "review_short": "Nov 23, 2026",
    "strip": {
      "label": "30 companies: 2 act, 1 push, 3 verify, 3 revive, 21 hold",
      "groups": [
        {
          "kind": "act",
          "word": "2 to act",
          "ids": [
            "ACC-045",
            "ACC-001"
          ]
        },
        {
          "kind": "push",
          "word": "1 to push",
          "ids": [
            "ACC-021"
          ]
        },
        {
          "kind": "find",
          "word": "3 to verify",
          "ids": [
            "ACC-077",
            "ACC-061",
            "ACC-005"
          ]
        },
        {
          "kind": "last_call",
          "word": "3 to revive",
          "ids": [
            "ACC-013",
            "ACC-073",
            "ACC-069"
          ]
        },
        {
          "kind": "rest",
          "word": "21 to hold",
          "ids": [
            "ACC-085",
            "ACC-089",
            "ACC-081",
            "ACC-017",
            "ACC-009",
            "ACC-041",
            "ACC-029",
            "ACC-025",
            "ACC-037",
            "ACC-109",
            "ACC-113",
            "ACC-105",
            "ACC-033",
            "ACC-097",
            "ACC-101",
            "ACC-093",
            "ACC-117",
            "ACC-065",
            "ACC-057",
            "ACC-049",
            "ACC-053"
          ]
        }
      ],
      "moved": [
        "ACC-045"
      ]
    }
  },
  {
    "review_short": "Nov 30, 2026",
    "strip": {
      "label": "30 companies: 2 act, 1 push, 4 verify, 2 revive, 21 hold",
      "groups": [
        {
          "kind": "act",
          "word": "2 to act",
          "ids": [
            "ACC-001",
            "ACC-045"
          ]
        },
        {
          "kind": "push",
          "word": "1 to push",
          "ids": [
            "ACC-021"
          ]
        },
        {
          "kind": "find",
          "word": "4 to verify",
          "ids": [
            "ACC-061",
            "ACC-077",
            "ACC-013",
            "ACC-005"
          ]
        },
        {
          "kind": "last_call",
          "word": "2 to revive",
          "ids": [
            "ACC-073",
            "ACC-069"
          ]
        },
        {
          "kind": "rest",
          "word": "21 to hold",
          "ids": [
            "ACC-085",
            "ACC-089",
            "ACC-081",
            "ACC-017",
            "ACC-009",
            "ACC-041",
            "ACC-029",
            "ACC-025",
            "ACC-037",
            "ACC-109",
            "ACC-113",
            "ACC-105",
            "ACC-033",
            "ACC-097",
            "ACC-101",
            "ACC-093",
            "ACC-117",
            "ACC-065",
            "ACC-057",
            "ACC-049",
            "ACC-053"
          ]
        }
      ],
      "moved": [
        "ACC-013"
      ]
    }
  }
];
export const NAMES: Record<string, string> = {
  "ACC-001": "ABC Corp",
  "ACC-045": "South Line Bank",
  "ACC-021": "Nimblepath Software",
  "ACC-061": "Silver Gate Retail",
  "ACC-077": "Golden Glen Clinics",
  "ACC-013": "Drumlin Foods",
  "ACC-005": "Hart & Voss Logistics",
  "ACC-073": "Golden Gate Retail",
  "ACC-069": "Golden Line Bank",
  "ACC-085": "Blue Gate Retail",
  "ACC-089": "Blue Glen Clinics",
  "ACC-081": "Blue Line Bank",
  "ACC-017": "Bramble Payments",
  "ACC-009": "Brightspan Utilities",
  "ACC-041": "Exposure Only Metals",
  "ACC-029": "North Park Foods",
  "ACC-025": "North Peak Health",
  "ACC-037": "North Wood Holdings",
  "ACC-109": "Oak Gate Retail",
  "ACC-113": "Oak Glen Clinics",
  "ACC-105": "Oak Line Bank",
  "ACC-033": "Plover Remarks",
  "ACC-097": "Red Gate Retail",
  "ACC-101": "Red Glen Clinics",
  "ACC-093": "Red Line Bank",
  "ACC-117": "River Peak Health",
  "ACC-065": "Silver Glen Clinics",
  "ACC-057": "Silver Line Bank",
  "ACC-049": "South Gate Retail",
  "ACC-053": "South Glen Clinics"
};
export const LABELS = {
  "next": "Next step",
  "path": "On each review date",
  "before": "The review date before",
  "after": "The review date after",
  "close": "Close",
  "earlier": "Earlier",
  "open": "Open",
  "date": "Review date",
  "moved": "Changed since the review date before"
};
export const HEADINGS: Record<MarkKind, string> = {
  "act": "Act",
  "push": "Push",
  "find": "Verify",
  "last_call": "Revive",
  "changed": "Changed",
  "rest": "Hold"
};
export const SECTIONS: { kind: MarkKind; heading: string; count: number; line: string; ids: string[] }[] = [
  {
    "kind": "act",
    "heading": "Act",
    "count": 2,
    "line": "A proposal or a verbal yes is in motion and the evidence is strong enough to act.",
    "ids": [
      "ACC-001",
      "ACC-045"
    ]
  },
  {
    "kind": "push",
    "heading": "Push",
    "count": 1,
    "line": "The company is moving, and a meeting or a qualification step is the right push.",
    "ids": [
      "ACC-021"
    ]
  },
  {
    "kind": "find",
    "heading": "Verify",
    "count": 4,
    "line": "The evidence is thin, a decision maker is missing, a conflict check is open, or a past champion has left.",
    "ids": [
      "ACC-061",
      "ACC-077",
      "ACC-013",
      "ACC-005"
    ]
  },
  {
    "kind": "last_call",
    "heading": "Revive",
    "count": 2,
    "line": "The company reached a live stage and then went quiet. One call, then stop.",
    "ids": [
      "ACC-073",
      "ACC-069"
    ]
  }
];
export const HOLD: { summary: string; groups: { step: string; companies: { id: string; name: string }[] }[] } = {
  "summary": "Hold: 21 companies need nothing this week",
  "groups": [
    {
      "step": "Nothing to chase. Record what was signed.",
      "companies": [
        {
          "id": "ACC-009",
          "name": "Brightspan Utilities"
        },
        {
          "id": "ACC-029",
          "name": "North Park Foods"
        },
        {
          "id": "ACC-025",
          "name": "North Peak Health"
        },
        {
          "id": "ACC-053",
          "name": "South Glen Clinics"
        }
      ]
    },
    {
      "step": "Stop the campaign.",
      "companies": [
        {
          "id": "ACC-081",
          "name": "Blue Line Bank"
        },
        {
          "id": "ACC-037",
          "name": "North Wood Holdings"
        },
        {
          "id": "ACC-093",
          "name": "Red Line Bank"
        },
        {
          "id": "ACC-065",
          "name": "Silver Glen Clinics"
        },
        {
          "id": "ACC-057",
          "name": "Silver Line Bank"
        }
      ]
    },
    {
      "step": "Invite them to a useful next step.",
      "companies": [
        {
          "id": "ACC-085",
          "name": "Blue Gate Retail"
        },
        {
          "id": "ACC-089",
          "name": "Blue Glen Clinics"
        },
        {
          "id": "ACC-097",
          "name": "Red Gate Retail"
        },
        {
          "id": "ACC-101",
          "name": "Red Glen Clinics"
        },
        {
          "id": "ACC-049",
          "name": "South Gate Retail"
        },
        {
          "id": "ACC-033",
          "name": "Plover Remarks"
        },
        {
          "id": "ACC-017",
          "name": "Bramble Payments"
        }
      ]
    },
    {
      "step": "Keep a light touch.",
      "companies": [
        {
          "id": "ACC-041",
          "name": "Exposure Only Metals"
        },
        {
          "id": "ACC-109",
          "name": "Oak Gate Retail"
        },
        {
          "id": "ACC-113",
          "name": "Oak Glen Clinics"
        },
        {
          "id": "ACC-105",
          "name": "Oak Line Bank"
        },
        {
          "id": "ACC-117",
          "name": "River Peak Health"
        }
      ]
    }
  ]
};
export const COMPANIES: (LineCompany & { open_label: string; open_name: string; quiet: number | null; since: string })[] = [
  {
    "id": "ACC-001",
    "name": "ABC Corp",
    "kind": "act",
    "step": "Move the verbal yes to a signature.",
    "step_short": "Get the signature",
    "why": "Send the signing paper to Elena Voss at ABC Corp. The verbal yes was on November 27, 2026, and no warning has been recorded since.",
    "reason_short": "Verbal yes · Nov 27, 2026 · no warning since",
    "who": "Elena Voss",
    "role": "CFO",
    "initials": "EV",
    "channel": "Email",
    "move": {
      "from": "Proposal",
      "to": "Verbal win"
    },
    "open_label": "Open ABC Corp",
    "open_name": "Open ABC Corp",
    "quiet": 3,
    "since": "New step this week"
  },
  {
    "id": "ACC-045",
    "name": "South Line Bank",
    "kind": "act",
    "step": "Follow up on the proposal.",
    "step_short": "Chase the proposal",
    "why": "Follow up with Carlos Rossi at South Line Bank. The proposal was sent on November 19, 2026 and legal review is not the open issue.",
    "reason_short": "Proposal sent · Nov 19, 2026",
    "who": "Carlos Rossi",
    "role": "CFO",
    "initials": "CR",
    "channel": "Email",
    "move": null,
    "open_label": "Open South Line Bank",
    "open_name": "Open South Line Bank",
    "quiet": 11,
    "since": "On this step since November 23"
  },
  {
    "id": "ACC-021",
    "name": "Nimblepath Software",
    "kind": "push",
    "step": "Keep discovery moving toward a proposal.",
    "step_short": "Next discovery step",
    "why": "Book the next discovery step with Grace Fischer at Nimblepath Software. The last meeting on the record was November 12, 2026.",
    "reason_short": "Last meeting · Nov 12, 2026",
    "who": "Grace Fischer",
    "role": "CFO",
    "initials": "GF",
    "channel": "Meeting",
    "move": null,
    "open_label": "Open Nimblepath Software",
    "open_name": "Open Nimblepath Software",
    "quiet": 18,
    "since": "On this step since November 16"
  },
  {
    "id": "ACC-061",
    "name": "Silver Gate Retail",
    "kind": "find",
    "step": "Follow up on the proposal.",
    "step_short": "Chase the proposal",
    "why": "Follow up with Zoe Ito at Silver Gate Retail. The proposal was sent on August 24, 2025 and legal review is not the open issue.",
    "reason_short": "Proposal sent · Aug 24, 2025",
    "who": "Zoe Ito",
    "role": "CFO",
    "initials": "ZI",
    "channel": "Email",
    "move": null,
    "open_label": "Open Silver Gate Retail",
    "open_name": "Open Silver Gate Retail",
    "quiet": 12,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-077",
    "name": "Golden Glen Clinics",
    "kind": "find",
    "step": "Follow up on the proposal.",
    "step_short": "Chase the proposal",
    "why": "Follow up with Leah Meyer at Golden Glen Clinics. The proposal was sent on an unknown date and legal review is not the open issue.",
    "reason_short": "Proposal sent",
    "who": "Leah Meyer",
    "role": "CFO",
    "initials": "LM",
    "channel": "Email",
    "move": null,
    "open_label": "Open Golden Glen Clinics",
    "open_name": "Open Golden Glen Clinics",
    "quiet": 31,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-013",
    "name": "Drumlin Foods",
    "kind": "find",
    "step": "Keep discovery moving toward a proposal.",
    "step_short": "Next discovery step",
    "why": "Book the next discovery step with Ingrid Joshi at Drumlin Foods. The last meeting on the record was November 24, 2026.",
    "reason_short": "Last meeting · Nov 24, 2026",
    "who": "Ingrid Joshi",
    "role": "CFO",
    "initials": "IJ",
    "channel": "Meeting",
    "move": {
      "from": "Stalled",
      "to": "Discovery"
    },
    "open_label": "Open Drumlin Foods",
    "open_name": "Open Drumlin Foods",
    "quiet": 6,
    "since": "New step this week"
  },
  {
    "id": "ACC-005",
    "name": "Hart & Voss Logistics",
    "kind": "find",
    "step": "Resolve the open conflict check before the next meeting.",
    "step_short": "Clear the conflict check",
    "why": "Do not push Hart & Voss Logistics while the conflict check is open. It was opened on June 25, 2026 and was still open on November 30, 2026.",
    "reason_short": "Conflict check open · since Jun 25, 2026",
    "who": "the risk partner",
    "role": "",
    "initials": "",
    "channel": "Internal",
    "move": null,
    "open_label": "Open Hart & Voss Logistics",
    "open_name": "Open Hart & Voss Logistics",
    "quiet": 62,
    "since": "On this step since November 11"
  },
  {
    "id": "ACC-073",
    "name": "Golden Gate Retail",
    "kind": "last_call",
    "step": "One revival call, then stop spending.",
    "step_short": "One last call",
    "why": "Golden Gate Retail reached a live stage and then went quiet for 634 days, as of November 30, 2026. Make one call to Diane Ng. If there is no answer, stop the spend.",
    "reason_short": "Quiet · 634 days",
    "who": "Diane Ng",
    "role": "",
    "initials": "DN",
    "channel": "Call",
    "move": null,
    "open_label": "Open Golden Gate Retail",
    "open_name": "Open Golden Gate Retail",
    "quiet": 634,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-069",
    "name": "Golden Line Bank",
    "kind": "last_call",
    "step": "One revival call, then stop spending.",
    "step_short": "One last call",
    "why": "Golden Line Bank reached a live stage and then went quiet for 678 days, as of November 30, 2026. Make one call to Lucas Engel. If there is no answer, stop the spend.",
    "reason_short": "Quiet · 678 days",
    "who": "Lucas Engel",
    "role": "",
    "initials": "LE",
    "channel": "Call",
    "move": null,
    "open_label": "Open Golden Line Bank",
    "open_name": "Open Golden Line Bank",
    "quiet": 678,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-085",
    "name": "Blue Gate Retail",
    "kind": "rest",
    "step": "Invite them to a useful next step.",
    "step_short": "Invite them",
    "why": "Send Gloria Vargas at Blue Gate Retail one useful invitation. They have shown interest, and there is no qualified pursuit yet.",
    "reason_short": "Interested · no qualified pursuit yet",
    "who": "Gloria Vargas",
    "role": "CFO",
    "initials": "GV",
    "channel": "Email",
    "move": null,
    "open_label": "Open Blue Gate Retail",
    "open_name": "Open Blue Gate Retail",
    "quiet": 682,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-089",
    "name": "Blue Glen Clinics",
    "kind": "rest",
    "step": "Invite them to a useful next step.",
    "step_short": "Invite them",
    "why": "Send Bianca Gupta at Blue Glen Clinics one useful invitation. They have shown interest, and there is no qualified pursuit yet.",
    "reason_short": "Interested · no qualified pursuit yet",
    "who": "Bianca Gupta",
    "role": "CFO",
    "initials": "BG",
    "channel": "Email",
    "move": null,
    "open_label": "Open Blue Glen Clinics",
    "open_name": "Open Blue Glen Clinics",
    "quiet": 433,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-081",
    "name": "Blue Line Bank",
    "kind": "rest",
    "step": "Stop the campaign.",
    "step_short": "Stop the campaign",
    "why": "Stop spending on Blue Line Bank. The loss was recorded on October 20, 2025. Reason: Lost after the proposal..",
    "reason_short": "Lost · Oct 20, 2025",
    "who": "the relationship partner",
    "role": "",
    "initials": "",
    "channel": "",
    "move": null,
    "open_label": "Open Blue Line Bank",
    "open_name": "Open Blue Line Bank",
    "quiet": 436,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-017",
    "name": "Bramble Payments",
    "kind": "rest",
    "step": "Invite them to a useful next step.",
    "step_short": "Invite them",
    "why": "Send Anton Santos at Bramble Payments one useful invitation. They have shown interest, and there is no qualified pursuit yet.",
    "reason_short": "Interested · no qualified pursuit yet",
    "who": "Anton Santos",
    "role": "CFO",
    "initials": "AS",
    "channel": "Email",
    "move": null,
    "open_label": "Open Bramble Payments",
    "open_name": "Open Bramble Payments",
    "quiet": 140,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-009",
    "name": "Brightspan Utilities",
    "kind": "rest",
    "step": "Nothing to chase. Record what was signed.",
    "step_short": "Nothing to chase",
    "why": "Brightspan Utilities is signed as of November 30, 2026. AI assurance review for $360,000 was signed on September 29, 2025.",
    "reason_short": "Signed · as of Nov 30, 2026",
    "who": "the relationship partner",
    "role": "",
    "initials": "",
    "channel": "",
    "move": null,
    "open_label": "Open Brightspan Utilities",
    "open_name": "Open Brightspan Utilities",
    "quiet": 277,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-041",
    "name": "Exposure Only Metals",
    "kind": "rest",
    "step": "Keep a light touch.",
    "step_short": "Light touch",
    "why": "Keep Exposure Only Metals on a light touch. As of November 30, 2026 there is no live pursuit to push.",
    "reason_short": "No live pursuit · Nov 30, 2026",
    "who": "a named contact, once you have one",
    "role": "",
    "initials": "",
    "channel": "Email",
    "move": null,
    "open_label": "Open Exposure Only Metals",
    "open_name": "Open Exposure Only Metals",
    "quiet": null,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-029",
    "name": "North Park Foods",
    "kind": "rest",
    "step": "Nothing to chase. Record what was signed.",
    "step_short": "Nothing to chase",
    "why": "North Park Foods is signed as of November 30, 2026. AI assurance review for $340,000 was signed on October 6, 2025.",
    "reason_short": "Signed · as of Nov 30, 2026",
    "who": "the relationship partner",
    "role": "",
    "initials": "",
    "channel": "",
    "move": null,
    "open_label": "Open North Park Foods",
    "open_name": "Open North Park Foods",
    "quiet": 420,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-025",
    "name": "North Peak Health",
    "kind": "rest",
    "step": "Nothing to chase. Record what was signed.",
    "step_short": "Nothing to chase",
    "why": "North Peak Health is signed as of November 30, 2026. AI assurance review for $340,000 was signed on August 23, 2025.",
    "reason_short": "Signed · as of Nov 30, 2026",
    "who": "the relationship partner",
    "role": "",
    "initials": "",
    "channel": "",
    "move": null,
    "open_label": "Open North Peak Health",
    "open_name": "Open North Peak Health",
    "quiet": 464,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-037",
    "name": "North Wood Holdings",
    "kind": "rest",
    "step": "Stop the campaign.",
    "step_short": "Stop the campaign",
    "why": "Stop spending on North Wood Holdings. The loss was recorded on June 14, 2025. Reason: Lost after the proposal..",
    "reason_short": "Lost · Jun 14, 2025",
    "who": "the relationship partner",
    "role": "",
    "initials": "",
    "channel": "",
    "move": null,
    "open_label": "Open North Wood Holdings",
    "open_name": "Open North Wood Holdings",
    "quiet": 564,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-109",
    "name": "Oak Gate Retail",
    "kind": "rest",
    "step": "Keep a light touch.",
    "step_short": "Light touch",
    "why": "Keep Oak Gate Retail on a light touch. As of November 30, 2026 there is no live pursuit to push.",
    "reason_short": "No live pursuit · Nov 30, 2026",
    "who": "a named contact, once you have one",
    "role": "",
    "initials": "",
    "channel": "Email",
    "move": null,
    "open_label": "Open Oak Gate Retail",
    "open_name": "Open Oak Gate Retail",
    "quiet": null,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-113",
    "name": "Oak Glen Clinics",
    "kind": "rest",
    "step": "Keep a light touch.",
    "step_short": "Light touch",
    "why": "Keep Oak Glen Clinics on a light touch. As of November 30, 2026 there is no live pursuit to push.",
    "reason_short": "No live pursuit · Nov 30, 2026",
    "who": "a named contact, once you have one",
    "role": "",
    "initials": "",
    "channel": "Email",
    "move": null,
    "open_label": "Open Oak Glen Clinics",
    "open_name": "Open Oak Glen Clinics",
    "quiet": null,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-105",
    "name": "Oak Line Bank",
    "kind": "rest",
    "step": "Keep a light touch.",
    "step_short": "Light touch",
    "why": "Keep Oak Line Bank on a light touch. As of November 30, 2026 there is no live pursuit to push.",
    "reason_short": "No live pursuit · Nov 30, 2026",
    "who": "a named contact, once you have one",
    "role": "",
    "initials": "",
    "channel": "Email",
    "move": null,
    "open_label": "Open Oak Line Bank",
    "open_name": "Open Oak Line Bank",
    "quiet": null,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-033",
    "name": "Plover Remarks",
    "kind": "rest",
    "step": "Invite them to a useful next step.",
    "step_short": "Invite them",
    "why": "Send Peter Lund at Plover Remarks one useful invitation. They have shown interest, and there is no qualified pursuit yet.",
    "reason_short": "Interested · no qualified pursuit yet",
    "who": "Peter Lund",
    "role": "CFO",
    "initials": "PL",
    "channel": "Email",
    "move": null,
    "open_label": "Open Plover Remarks",
    "open_name": "Open Plover Remarks",
    "quiet": 475,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-097",
    "name": "Red Gate Retail",
    "kind": "rest",
    "step": "Invite them to a useful next step.",
    "step_short": "Invite them",
    "why": "Send Omar Banerjee at Red Gate Retail one useful invitation. They have shown interest, and there is no qualified pursuit yet.",
    "reason_short": "Interested · no qualified pursuit yet",
    "who": "Omar Banerjee",
    "role": "",
    "initials": "OB",
    "channel": "Email",
    "move": null,
    "open_label": "Open Red Gate Retail",
    "open_name": "Open Red Gate Retail",
    "quiet": 540,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-101",
    "name": "Red Glen Clinics",
    "kind": "rest",
    "step": "Invite them to a useful next step.",
    "step_short": "Invite them",
    "why": "Send Farah Mbeki at Red Glen Clinics one useful invitation. They have shown interest, and there is no qualified pursuit yet.",
    "reason_short": "Interested · no qualified pursuit yet",
    "who": "Farah Mbeki",
    "role": "",
    "initials": "FM",
    "channel": "Email",
    "move": null,
    "open_label": "Open Red Glen Clinics",
    "open_name": "Open Red Glen Clinics",
    "quiet": 676,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-093",
    "name": "Red Line Bank",
    "kind": "rest",
    "step": "Stop the campaign.",
    "step_short": "Stop the campaign",
    "why": "Stop spending on Red Line Bank. The loss was recorded on September 2, 2025. Reason: Lost after the proposal..",
    "reason_short": "Lost · Sep 2, 2025",
    "who": "the relationship partner",
    "role": "",
    "initials": "",
    "channel": "",
    "move": null,
    "open_label": "Open Red Line Bank",
    "open_name": "Open Red Line Bank",
    "quiet": 484,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-117",
    "name": "River Peak Health",
    "kind": "rest",
    "step": "Keep a light touch.",
    "step_short": "Light touch",
    "why": "Keep River Peak Health on a light touch. As of November 30, 2026 there is no live pursuit to push.",
    "reason_short": "No live pursuit · Nov 30, 2026",
    "who": "a named contact, once you have one",
    "role": "",
    "initials": "",
    "channel": "Email",
    "move": null,
    "open_label": "Open River Peak Health",
    "open_name": "Open River Peak Health",
    "quiet": null,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-065",
    "name": "Silver Glen Clinics",
    "kind": "rest",
    "step": "Stop the campaign.",
    "step_short": "Stop the campaign",
    "why": "Stop spending on Silver Glen Clinics. The loss was recorded on October 14, 2025. Reason: Lost after the proposal..",
    "reason_short": "Lost · Oct 14, 2025",
    "who": "the relationship partner",
    "role": "",
    "initials": "",
    "channel": "",
    "move": null,
    "open_label": "Open Silver Glen Clinics",
    "open_name": "Open Silver Glen Clinics",
    "quiet": 442,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-057",
    "name": "Silver Line Bank",
    "kind": "rest",
    "step": "Stop the campaign.",
    "step_short": "Stop the campaign",
    "why": "Stop spending on Silver Line Bank. The loss was recorded on March 17, 2025. Reason: Declined after the referral..",
    "reason_short": "Lost · Mar 17, 2025",
    "who": "the relationship partner",
    "role": "",
    "initials": "",
    "channel": "",
    "move": null,
    "open_label": "Open Silver Line Bank",
    "open_name": "Open Silver Line Bank",
    "quiet": 647,
    "since": "On this step since May 12, 2025"
  },
  {
    "id": "ACC-049",
    "name": "South Gate Retail",
    "kind": "rest",
    "step": "Invite them to a useful next step.",
    "step_short": "Invite them",
    "why": "Send Vera Clarke at South Gate Retail one useful invitation. They have shown interest, and there is no qualified pursuit yet.",
    "reason_short": "Interested · no qualified pursuit yet",
    "who": "Vera Clarke",
    "role": "CFO",
    "initials": "VC",
    "channel": "Email",
    "move": null,
    "open_label": "Open South Gate Retail",
    "open_name": "Open South Gate Retail",
    "quiet": 433,
    "since": "On this step since November 11, 2025"
  },
  {
    "id": "ACC-053",
    "name": "South Glen Clinics",
    "kind": "rest",
    "step": "Nothing to chase. Record what was signed.",
    "step_short": "Nothing to chase",
    "why": "South Glen Clinics is signed as of November 30, 2026. AI assurance review for $340,000 was signed on January 2, 2026.",
    "reason_short": "Signed · as of Nov 30, 2026",
    "who": "the relationship partner",
    "role": "",
    "initials": "",
    "channel": "",
    "move": null,
    "open_label": "Open South Glen Clinics",
    "open_name": "Open South Glen Clinics",
    "quiet": 332,
    "since": "On this step since May 12"
  }
];
export const NUMBERS: { key: string; n: number | null; of?: number; short: string }[] = [
  {
    "key": "need",
    "n": 9,
    "of": 30,
    "short": "need you"
  },
  {
    "key": "changed",
    "n": 2,
    "short": "changed"
  },
  {
    "key": "records",
    "n": 4,
    "short": "new records"
  },
  {
    "key": "signed",
    "n": 4,
    "short": "signed"
  }
];
export const FIRST_NUMBERS: { key: string; n: number | null; of?: number; short: string }[] = [
  {
    "key": "need",
    "n": 8,
    "of": 30,
    "short": "need you"
  },
  {
    "key": "changed",
    "n": null,
    "short": "changed"
  },
  {
    "key": "records",
    "n": 328,
    "short": "new records"
  },
  {
    "key": "signed",
    "n": 0,
    "short": "signed"
  }
];
export const PRIORITY = {
  "n": "94",
  "short": "attention points",
  "title": "Why this priority"
};
export const NEXT = {
  "label": "Next step",
  "step": "Move the verbal yes to a signature.",
  "who": "Elena Voss",
  "channel": "Email",
  "why": "Send the signing paper to Elena Voss at ABC Corp. The verbal yes was on November 27, 2026, and no warning has been recorded since.",
  "step_short": "Get the signature",
  "reason_short": "Verbal yes · Nov 27, 2026 · no warning since",
  "role": "CFO",
  "initials": "EV"
};
export const STAGES: { id: string; name: string; state: string; stages: StageStep[] }[] = [
  {
    "id": "ACC-001",
    "name": "ABC Corp",
    "state": "the stage now",
    "stages": [
      {
        "stage": "Aware",
        "short": "Aware",
        "full": "Identified — aware",
        "state": "done"
      },
      {
        "stage": "Interested",
        "short": "Interested",
        "full": "Identified — interested",
        "state": "done"
      },
      {
        "stage": "Qualified Lead",
        "short": "Qualified",
        "full": "Qualified",
        "state": "done"
      },
      {
        "stage": "Active Conversation",
        "short": "Discovery",
        "full": "Discovery",
        "state": "done"
      },
      {
        "stage": "Proposal / RFP",
        "short": "Proposal",
        "full": "Proposal",
        "state": "done"
      },
      {
        "stage": "Verbal Commitment",
        "short": "Verbal win",
        "full": "Verbal win",
        "state": "now"
      },
      {
        "stage": "Signed Agreement",
        "short": "Signed",
        "full": "Signed",
        "state": "next"
      }
    ]
  },
  {
    "id": "ACC-005",
    "name": "Hart & Voss Logistics",
    "state": "stalled",
    "stages": [
      {
        "stage": "Aware",
        "short": "Aware",
        "full": "Identified — aware",
        "state": "done"
      },
      {
        "stage": "Interested",
        "short": "Interested",
        "full": "Identified — interested",
        "state": "done"
      },
      {
        "stage": "Qualified Lead",
        "short": "Qualified",
        "full": "Qualified",
        "state": "done"
      },
      {
        "stage": "Active Conversation",
        "short": "Discovery",
        "full": "Discovery",
        "state": "done"
      },
      {
        "stage": "Stalled",
        "short": "Stalled",
        "full": "Stalled",
        "state": "now"
      },
      {
        "stage": "Proposal / RFP",
        "short": "Proposal",
        "full": "Proposal",
        "state": "next"
      },
      {
        "stage": "Verbal Commitment",
        "short": "Verbal win",
        "full": "Verbal win",
        "state": "next"
      },
      {
        "stage": "Signed Agreement",
        "short": "Signed",
        "full": "Signed",
        "state": "next"
      }
    ]
  },
  {
    "id": "ACC-081",
    "name": "Blue Line Bank",
    "state": "lost",
    "stages": [
      {
        "stage": "Aware",
        "short": "Aware",
        "full": "Identified — aware",
        "state": "done"
      },
      {
        "stage": "Interested",
        "short": "Interested",
        "full": "Identified — interested",
        "state": "done"
      },
      {
        "stage": "Qualified Lead",
        "short": "Qualified",
        "full": "Qualified",
        "state": "done"
      },
      {
        "stage": "Active Conversation",
        "short": "Discovery",
        "full": "Discovery",
        "state": "done"
      },
      {
        "stage": "Proposal / RFP",
        "short": "Proposal",
        "full": "Proposal",
        "state": "done"
      },
      {
        "stage": "Lost",
        "short": "Closed lost",
        "full": "Closed lost",
        "state": "now"
      }
    ]
  },
  {
    "id": "ACC-009",
    "name": "Brightspan Utilities",
    "state": "signed: the last stage now",
    "stages": [
      {
        "stage": "Aware",
        "short": "Aware",
        "full": "Identified — aware",
        "state": "done"
      },
      {
        "stage": "Interested",
        "short": "Interested",
        "full": "Identified — interested",
        "state": "done"
      },
      {
        "stage": "Qualified Lead",
        "short": "Qualified",
        "full": "Qualified",
        "state": "done"
      },
      {
        "stage": "Active Conversation",
        "short": "Discovery",
        "full": "Discovery",
        "state": "done"
      },
      {
        "stage": "Proposal / RFP",
        "short": "Proposal",
        "full": "Proposal",
        "state": "done"
      },
      {
        "stage": "Verbal Commitment",
        "short": "Verbal win",
        "full": "Verbal win",
        "state": "done"
      },
      {
        "stage": "Signed Agreement",
        "short": "Signed",
        "full": "Signed",
        "state": "now"
      }
    ]
  },
  {
    "id": "ACC-041",
    "name": "Exposure Only Metals",
    "state": "the first stage now",
    "stages": [
      {
        "stage": "Aware",
        "short": "Aware",
        "full": "Identified — aware",
        "state": "now"
      },
      {
        "stage": "Interested",
        "short": "Interested",
        "full": "Identified — interested",
        "state": "next"
      },
      {
        "stage": "Qualified Lead",
        "short": "Qualified",
        "full": "Qualified",
        "state": "next"
      },
      {
        "stage": "Active Conversation",
        "short": "Discovery",
        "full": "Discovery",
        "state": "next"
      },
      {
        "stage": "Proposal / RFP",
        "short": "Proposal",
        "full": "Proposal",
        "state": "next"
      },
      {
        "stage": "Verbal Commitment",
        "short": "Verbal win",
        "full": "Verbal win",
        "state": "next"
      },
      {
        "stage": "Signed Agreement",
        "short": "Signed",
        "full": "Signed",
        "state": "next"
      }
    ]
  }
];
