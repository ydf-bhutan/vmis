import {
  LegalContactDetails,
  LegalDefinitions,
  LegalPage,
  type LegalSection,
} from "./legal-page"

const sections: LegalSection[] = [
  {
    id: "who-we-are",
    title: "Who we are",
    body: (
      <>
        <p>
          The Volunteer Management Information System (“VMIS”) is run by the
          Bhutan Youth Development Fund (“YDF”, “we”, “us”) for its volunteer
          network, Young Volunteers In Action (“Y-VIA”). YDF is responsible for
          the personal information described here.
        </p>
        <p>
          This policy covers the public website and the signed-in dashboard. It
          is written with the privacy and data protection rules of the
          Information, Communications and Media Act of Bhutan 2018 in mind.
        </p>
      </>
    ),
  },
  {
    id: "what-we-collect",
    title: "What we collect",
    body: (
      <>
        <p>
          Most of what we hold comes from you. The rest is created when you take
          part in activities, or supplied by the coordinators who work with you.
          We ask for different things at different stages, so creating an
          account needs far less than joining an event.
        </p>
        <LegalDefinitions
          items={[
            {
              term: "Account",
              detail:
                "Your first name, last name if you give one, email address, username and password. We store a scrambled (hashed) form of your password, never the password itself.",
            },
            {
              term: "Profile",
              detail:
                "Date of birth, gender, marital status, nationality, citizenship identity (CID) number if you have one, phone number, current address, qualification, education, a short bio, why you want to volunteer, and a photo if you add one.",
            },
            {
              term: "Parent or guardian",
              detail:
                "Their name, relationship to you, phone number, email if given, and the signed consent form.",
            },
            {
              term: "Skills and affiliations",
              detail:
                "Your Organizations / Institutions, skills and achievements, and the documents you upload as evidence.",
            },
            {
              term: "Coordinator applications",
              detail:
                "Your designation, reasons for applying, letter of interest or appointment, and your certificate for training on preventing sexual exploitation and abuse (PSEA).",
            },
            {
              term: "Participation",
              detail:
                "Events you save or register for, check-in and check-out times, service hours, awards, certificates and event feedback.",
            },
            {
              term: "What you write",
              detail:
                "Testimonials, feedback, comments, reports and conversations with Vimo, our AI assistant.",
            },
            {
              term: "Technical and security",
              detail:
                "The IP address and browser type used to sign in, sign-in times, failed sign-in attempts, and a record of important actions taken in VMIS.",
            },
          ]}
        />
        <p>
          If you check in to an event by scanning a QR code, your browser asks
          before using the camera. The camera is used only to read the code. We
          don’t collect your device’s location, and we don’t use advertising or
          analytics trackers.
        </p>
        <p>
          Please don’t upload health, financial or other sensitive information
          unless we have asked for it.
        </p>
      </>
    ),
  },
  {
    id: "how-we-use-it",
    title: "How we use it",
    body: (
      <>
        <p>We use personal information to:</p>
        <ul>
          <li>create your account, confirm your email and keep it secure;</li>
          <li>
            check that you can take part, including your age, affiliation and
            guardian consent;
          </li>
          <li>review volunteer, membership and coordinator applications;</li>
          <li>
            run events, record attendance and service hours, and issue awards
            and certificates;
          </li>
          <li>
            send messages about your account, applications, events and
            announcements;
          </li>
          <li>keep young people safe and look into concerns;</li>
          <li>
            report on and improve Y-VIA programmes, using totals rather than
            names wherever we can;
          </li>
          <li>meet our legal duties.</li>
        </ul>
        <p>
          We collect and use your information with your permission, which you
          give when you create an account and when you submit a form, or where
          the law requires or allows it. We don’t sell personal information, and
          we don’t use it for advertising. Decisions on applications, consent
          and appointments are made by people, not by software.
        </p>
      </>
    ),
  },
  {
    id: "children",
    title: "Children and guardian consent",
    body: (
      <>
        <p>
          Y-VIA welcomes volunteers aged 8 to 24, so many of our members are
          children. In this policy, a child is anyone under 18.
        </p>
        <ul>
          <li>
            If you are under 18, ask a parent or guardian to read this policy
            and agree before you create an account.
          </li>
          <li>
            We ask for a consent form signed by a parent or guardian, and a
            reviewer checks it before a child can take part in events.
          </li>
          <li>
            Depending on programme rules, we may ask volunteers over 18 for a
            consent form too.
          </li>
          <li>
            Consent forms and guardian details are kept apart from the volunteer
            directory. Only the volunteer and authorized reviewers can open
            them.
          </li>
        </ul>
        <p>
          A parent or guardian can ask to see, correct or remove their child’s
          information, or withdraw consent, by contacting us. If consent is
          withdrawn, the child can no longer take part in activities that need
          it. If you think a child has given us information without permission,
          tell us and we will look into it promptly.
        </p>
      </>
    ),
  },
  {
    id: "who-can-see-it",
    title: "Who can see it",
    body: (
      <>
        <h3>Inside YDF and Y-VIA</h3>
        <p>
          Access depends on a person’s role. Coordinators see the volunteers,
          Organizations / Institutions and events they are responsible for.
          Authorized YDF staff can see more widely in order to run the
          programme. People with access to an event’s participant list may also
          see participants’ profile photos.
        </p>
        <h3>The public</h3>
        <p>Volunteer profiles are not public. These things can be:</p>
        <ul>
          <li>
            <strong>Testimonials.</strong> If we publish one, your name, role
            and the experience you described appear on the website. You can
            withdraw it at any time.
          </li>
          <li>
            <strong>Coordinator profiles.</strong> If a coordinator chooses to
            submit one and it is approved, their name, portrait, introduction,
            quote and appointment are shown. They can hide it at any time.
          </li>
          <li>
            <strong>Certificates.</strong> Anyone with a certificate’s
            verification link can see the volunteer’s name, the event or badge,
            the verified hours, the certificate number and whether it is valid.
            Share the link or QR code only with people you want to see this.
          </li>
        </ul>
        <h3>Services that help us run VMIS</h3>
        <ul>
          <li>
            Hosting, file storage and email delivery providers, which handle
            information on our behalf.
          </li>
          <li>
            Cloudflare Turnstile, which checks that requests such as signing in
            and signing up come from a person. It receives technical details
            such as your IP address and browser information.
          </li>
          <li>
            The AI provider that powers Vimo, described in the next section.
          </li>
          <li>
            YouTube, when you view a page with a video or its preview image.
            YouTube then receives your IP address, and may store information on
            your device if you play the video.
          </li>
        </ul>
        <p>
          Some of these services may handle information outside Bhutan. We
          remain responsible for information we pass to them, and we require
          them to protect it and use it only for the service they provide to us.
        </p>
        <h3>When the law or safety requires it</h3>
        <p>
          We may share information with the police, a court or a child
          protection authority where the law requires or allows it. For any
          other sharing with a third party, we will ask for your written
          permission first.
        </p>
      </>
    ),
  },
  {
    id: "vimo",
    title: "Vimo, our AI assistant",
    body: (
      <>
        <p>
          Using Vimo is optional. When you send a message, we pass it to an
          outside AI provider, along with recent parts of the conversation and
          any VMIS guidance or programme figures needed to answer it. VMIS is
          designed not to add volunteer lists, contact details or uploaded files
          to those requests.
        </p>
        <p>
          What you type may be sent as you wrote it, so leave out passwords,
          identity numbers and private details about yourself or anyone else.
          Your conversations are saved to your account until you delete them.
          You can do that from the conversation history.
        </p>
        <p>
          Vimo can help authorized staff draw up a volunteer shortlist. VMIS
          does the matching itself, and a person reviews and confirms the
          result.
        </p>
      </>
    ),
  },
  {
    id: "cookies",
    title: "Cookies and browser storage",
    body: (
      <>
        <p>
          We use only what VMIS needs to work and to remember your settings.
        </p>
        <LegalDefinitions
          items={[
            {
              term: "Sign-in cookie",
              detail:
                "Keeps you signed in, normally for up to 7 days. Without it you can’t stay signed in.",
            },
            {
              term: "Email verification cookie",
              detail:
                "Lets you finish confirming your email if you leave the page. It lasts 15 minutes. Without it you may have to start that step again.",
            },
            {
              term: "Menu preference cookie",
              detail:
                "Remembers whether the dashboard menu is open, for 7 days. Without it the menu returns to its usual state.",
            },
            {
              term: "Browser storage",
              detail:
                "Remembers menu shortcuts, report filters, unfinished event forms and when we last asked for feedback. It stays on your device until you clear it or, for report filters, close the tab.",
            },
          ]}
        />
        <p>
          You can block or clear these in your browser settings. The public
          pages will still work, but you won’t be able to stay signed in without
          the sign-in cookie. Cloudflare and YouTube may set cookies of their
          own, which their policies explain.
        </p>
      </>
    ),
  },
  {
    id: "how-long",
    title: "How long we keep it",
    body: (
      <>
        <p>
          We keep information for as long as we need it for the purposes above.
          When it is no longer needed, we delete it or remove anything that
          identifies you.
        </p>
        <ul>
          <li>
            <strong>While your account is open,</strong> we keep your profile,
            participation and review history.
          </li>
          <li>
            <strong>If you delete your account,</strong> you lose access at once
            and your profile leaves our directories. This closes the account but
            does not erase your records. We keep them so that service hours and
            certificates can still be verified, and for safeguarding and audit.
          </li>
          <li>
            <strong>Dashboard notifications</strong> are normally deleted after
            180 days.
          </li>
          <li>
            <strong>Uploads you start but don’t submit</strong> are temporary
            and are cleared away.
          </li>
        </ul>
        <p>
          To have retained records removed, send us a request as described
          below.
        </p>
      </>
    ),
  },
  {
    id: "your-choices",
    title: "Your choices and rights",
    body: (
      <>
        <p>You can:</p>
        <ul>
          <li>
            <strong>See and correct</strong> most of your information under My
            profile. Your email address has to be changed by an administrator.
          </li>
          <li>
            <strong>Leave out</strong> anything that isn’t required. If you
            leave out something required, we may not be able to approve your
            application or register you for events.
          </li>
          <li>
            <strong>Withdraw or delete</strong> your testimonials, and delete
            your Vimo conversations.
          </li>
          <li>
            <strong>Close your account</strong> from Account settings, under
            Security.
          </li>
          <li>
            <strong>Ask us</strong> for a copy of your information, to correct
            or remove it, to stop using it in a particular way, or to stop
            sending you messages that aren’t essential to your account.
          </li>
        </ul>
        <p>
          Email us to make a request. We will need to confirm who you are first.
          If we can’t do all of what you ask, for example because a record is
          needed for safeguarding or by law, we will explain why.
        </p>
      </>
    ),
  },
  {
    id: "security",
    title: "How we protect it",
    body: (
      <>
        <p>
          We limit access by role, hash passwords, limit repeated sign-in
          attempts, keep uploaded documents private and record important
          actions. You can add an authenticator app to your account for extra
          protection.
        </p>
        <p>
          No system is completely secure. If a breach is likely to put you at
          risk, we will tell you, and the relevant authorities where the law
          requires it. If you think someone else has used your account, change
          your password and contact us straight away.
        </p>
      </>
    ),
  },
  {
    id: "changes",
    title: "Changes to this policy",
    body: (
      <p>
        We may update this policy as VMIS or the law changes. The date at the
        top shows the current version. If a change is significant, we will tell
        you in VMIS or by email before it takes effect, and ask for your
        permission again where the law requires it.
      </p>
    ),
  },
  {
    id: "contact",
    title: "Contact us",
    body: (
      <>
        <p>
          For questions, requests or complaints about your information, write to
          us with “VMIS privacy” in the subject line.
        </p>
        <LegalContactDetails />
        <p>
          If you aren’t satisfied with our answer, you may take the matter to
          the competent authorities in Bhutan.
        </p>
      </>
    ),
  },
]

export function PrivacyPolicy() {
  return (
    <LegalPage
      title="Privacy policy"
      introduction="How we collect, use and look after your personal information when you use VMIS and volunteer with Y-VIA."
      summary={[
        "We collect what we need to run Y-VIA safely and recognise your service.",
        "We don’t sell your information, show adverts or use analytics trackers.",
        "If you are under 18, a parent or guardian must agree first.",
        "Your profile is not public. Access is limited to people who run the programme.",
        "You can ask to see, correct or remove your information at any time.",
      ]}
      sections={sections}
      related={{ label: "terms of service", href: "/terms" }}
    />
  )
}
