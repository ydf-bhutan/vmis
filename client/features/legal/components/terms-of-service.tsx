import Link from "next/link"

import { LegalContactDetails, LegalPage, type LegalSection } from "./legal-page"

const sections: LegalSection[] = [
  {
    id: "agreement",
    title: "About these terms",
    body: (
      <>
        <p>
          These terms are an agreement between you and the Bhutan Youth
          Development Fund (“YDF”, “we”, “us”). They cover the Volunteer
          Management Information System (“VMIS”), which supports Young
          Volunteers In Action (“Y-VIA”).
        </p>
        <p>
          You accept them when you create an account, or by using VMIS if an
          account was made for you. If you don’t agree, please don’t use VMIS.
          Our <Link href="/privacy">privacy policy</Link> explains how we handle
          your information.
        </p>
      </>
    ),
  },
  {
    id: "who-can-use",
    title: "Who can use VMIS",
    body: (
      <>
        <ul>
          <li>
            Y-VIA volunteer registration is for young people aged 8 to 24.
            Coordinators, YDF staff and others may use VMIS for their own roles.
          </li>
          <li>
            If you are under 18, a parent or guardian must read and agree to
            these terms with you before you create an account. They accept them
            on your behalf and are responsible for supervising your use.
          </li>
          <li>
            You may also need a signed consent form before you can join events.
          </li>
        </ul>
        <p>
          Creating an account doesn’t make you a volunteer or coordinator. Those
          roles need a separate application and approval.
        </p>
      </>
    ),
  },
  {
    id: "your-account",
    title: "Your account",
    body: (
      <>
        <p>You agree to:</p>
        <ul>
          <li>give accurate information and keep it up to date;</li>
          <li>have one account, and use only your own;</li>
          <li>
            keep your password and security codes private, and tell us quickly
            if someone else may have used your account.
          </li>
        </ul>
        <p>
          You are responsible for what happens through your account unless it
          was used without your permission and you weren’t at fault.
        </p>
      </>
    ),
  },
  {
    id: "volunteering",
    title: "Taking part as a volunteer",
    body: (
      <>
        <ul>
          <li>
            Volunteering is your choice. It isn’t employment, and using VMIS
            doesn’t create a right to a job, wage or benefit. If an event offers
            an allowance, its page will say so.
          </li>
          <li>
            Each event can have its own requirements, such as age, skills or
            places available. Registering doesn’t guarantee a place.
          </li>
          <li>
            Tell the organizer about anything that affects your safety, and
            follow their safety instructions. Don’t take part if you feel unwell
            or unsafe.
          </li>
          <li>
            If you can’t attend, cancel as early as you can so that someone else
            can take the place.
          </li>
        </ul>
        <p>
          Event details can change, and organizers may postpone or cancel an
          event.
        </p>
      </>
    ),
  },
  {
    id: "conduct",
    title: "Conduct and safeguarding",
    body: (
      <>
        <p>
          Y-VIA must be safe and respectful for everyone, above all for
          children. You must not:
        </p>
        <ul>
          <li>
            harass, bully, threaten, exploit or discriminate against anyone;
          </li>
          <li>
            use VMIS to contact a child for any purpose outside Y-VIA
            activities;
          </li>
          <li>
            share another person’s details, photos or documents without
            permission;
          </li>
          <li>
            give false information, pretend to be someone else, or record
            attendance or hours that didn’t happen;
          </li>
          <li>
            upload anything unlawful, offensive, infringing or harmful,
            including malware;
          </li>
          <li>
            get around security or access limits, collect data in bulk, or
            disrupt the service.
          </li>
        </ul>
        <p>
          If someone is in immediate danger, contact the police or emergency
          services first. Report any other safeguarding concern to your
          coordinator or YDF. If it involves your coordinator, go straight to
          YDF. We take concerns seriously and may pass them to the authorities.
        </p>
      </>
    ),
  },
  {
    id: "coordinators",
    title: "Extra duties for coordinators and staff",
    body: (
      <>
        <p>If you can see other people’s information, you must:</p>
        <ul>
          <li>use it only for your Y-VIA role, and open only what you need;</li>
          <li>
            keep it confidential, store any downloads securely, and delete them
            when they are no longer needed;
          </li>
          <li>
            review applications, attendance and hours fairly and accurately;
          </li>
          <li>
            complete any training your role requires, including training on
            preventing sexual exploitation and abuse (PSEA), and follow YDF’s
            safeguarding policy;
          </li>
          <li>
            report suspected abuse, misconduct or a safeguarding concern to YDF
            within 24 hours, and report any loss or leak of information straight
            away.
          </li>
        </ul>
        <p>The duty of confidentiality continues after your role ends.</p>
      </>
    ),
  },
  {
    id: "your-content",
    title: "What you submit",
    body: (
      <>
        <p>
          You keep ownership of what you write and upload. You allow us to
          store, review, copy and display it as needed to run VMIS and Y-VIA.
          This permission is free of charge. It ends when we no longer hold the
          content.
        </p>
        <p>
          You confirm that you have the right to share it, and permission from
          anyone who can be identified in it. For a child, that means a parent
          or guardian’s permission.
        </p>
        <p>
          Testimonials appear publicly only after review, with your name and
          role. If you withdraw one, we will take it off the website, though we
          can’t recall copies other people have already made.
        </p>
      </>
    ),
  },
  {
    id: "records",
    title: "Service hours and certificates",
    body: (
      <>
        <p>
          Hours, skills, awards and certificates depend on the rules of each
          programme and on review. We may correct a record, or withdraw a
          certificate or award, if it was issued by mistake or based on false
          information. We will tell you why, and you can ask us to look again.
        </p>
        <p>
          A certificate confirms the Y-VIA service shown on it. It isn’t an
          academic or professional qualification. You must not alter or forge
          one.
        </p>
      </>
    ),
  },
  {
    id: "vimo",
    title: "Vimo, our AI assistant",
    body: (
      <p>
        Vimo can make mistakes. Check important answers against VMIS or with a
        coordinator, and don’t rely on it for medical, legal, safeguarding or
        emergency advice. Don’t enter passwords or other people’s private
        details. You remain responsible for decisions you make using its
        answers.
      </p>
    ),
  },
  {
    id: "our-content",
    title: "Our content and other websites",
    body: (
      <>
        <p>
          The YDF and Y-VIA names and logos, and the material we publish, belong
          to YDF or to those who have allowed us to use them. You may use VMIS
          and its resources for your own learning and for Y-VIA activities. Ask
          us before any other use.
        </p>
        <p>
          VMIS links to services we don’t control, such as YouTube and online
          meeting tools. Their own terms apply, and we aren’t responsible for
          them.
        </p>
      </>
    ),
  },
  {
    id: "availability",
    title: "Availability and changes to VMIS",
    body: (
      <p>
        We work to keep VMIS available and accurate, but we can’t promise that
        it will always be uninterrupted or free of errors. We may change, pause
        or end features, and will give notice of major changes where we
        reasonably can. Keep your own copies of certificates and other important
        documents.
      </p>
    ),
  },
  {
    id: "ending",
    title: "Suspending or closing an account",
    body: (
      <>
        <p>
          You can close your account at any time in Account settings. The{" "}
          <Link href="/privacy#how-long">privacy policy</Link> explains which
          records we keep afterwards.
        </p>
        <p>
          We may limit, suspend or close an account if someone breaks these
          terms, puts others at risk, or if the law requires it. Unless it would
          be unsafe or unlawful, we will give you the reason and a chance to
          respond. We may act at once to protect a child or the service. You can
          ask us to review a decision by contacting YDF.
        </p>
      </>
    ),
  },
  {
    id: "liability",
    title: "Our responsibility to you",
    body: (
      <>
        <p>
          Nothing in these terms limits responsibility that can’t be limited
          under the laws of Bhutan. That includes responsibility for death or
          injury caused by our negligence, for fraud, and for failing to protect
          personal information. Nothing here takes away the legal rights of a
          child.
        </p>
        <p>
          Beyond that, and as far as the law allows, we aren’t responsible for
          losses we couldn’t reasonably have foreseen, for events outside our
          control, or for the actions of people and services that don’t act for
          us.
        </p>
      </>
    ),
  },
  {
    id: "changes",
    title: "Changes to these terms",
    body: (
      <p>
        We may update these terms. The date at the top shows the current
        version. If a change is significant, we will tell you in VMIS or by
        email before it takes effect. If you don’t agree with it, you can close
        your account. If any part of these terms can’t be enforced, the rest
        still applies.
      </p>
    ),
  },
  {
    id: "law",
    title: "Law and disputes",
    body: (
      <p>
        The laws of the Kingdom of Bhutan apply to these terms. Please contact
        us first so that we can try to settle any problem together. If we can’t,
        the matter may be taken to the courts of Bhutan.
      </p>
    ),
  },
  {
    id: "contact",
    title: "Contact us",
    body: (
      <>
        <p>For questions about these terms, or to report a concern:</p>
        <LegalContactDetails />
      </>
    ),
  },
]

export function TermsOfService() {
  return (
    <LegalPage
      title="Terms of service"
      introduction="The rules for using VMIS and taking part in Y-VIA through it."
      summary={[
        "Give true information and keep your account to yourself.",
        "If you are under 18, a parent or guardian must agree with you.",
        "Treat everyone with respect, and report safeguarding concerns.",
        "Volunteering is your choice. It isn’t employment.",
        "You keep ownership of what you submit.",
      ]}
      sections={sections}
      related={{ label: "privacy policy", href: "/privacy" }}
    />
  )
}
