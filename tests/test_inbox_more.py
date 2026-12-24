import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_hire import ONE, hire, slurp
from test_inbox import CV, LONG, Mail
import inbox, sorting

SCAN = b"%PDF-1.4 a scan of some paper, no words"
JPG = b"\xff\xd8\xff" + b"x" * 99


class More(Mail):
    def setUp(self):
        super().setUp()
        for t in ("Part-time Driver", "Cashier"):
            self.H("job", "-", "--by", "ada", data=dict(ONE, title=t))

    def cv(self, n, f="cv.txt"):
        return f, CV.format(n, "")

    def js(self, *L, name="a.json"):
        with open(os.path.join(self.m, name), "w") as f:
            json.dump([dict({"date": "2027-01-12T09:00:00Z", "subject": "Baker", "sender": "Ann Ek <ann@x.example>"}, **x) for x in L], f)

    def one(self, *a, **k):
        self.mail(*a, **k)
        o, L = self.look()
        return next(e for e in L if e["mail"] == f"<{self.n}@x.example>")

    def edit(self, **k):
        L = self.plan()
        L[-1].update(k)
        with open(os.path.join(self.d, ".mail", "plan.json"), "w", encoding="utf-8") as f:
            json.dump(L, f)
        return self.H("inbox", "--save", "--by", "ada")

    def notes(self, w="liv"):
        return hire.Book(self.d).person(w)["notes"]

    # ---- 1, 2: nobody is dropped, and who is on the team

    def test_ways_an_application_arrives(self):
        self.mail("Ann Ek <ann@x.example>", "Application: Baker", LONG, self.cv("Ann Ek"), List_Id="jobs <jobs.kiln.example>", Precedence="list", List_Unsubscribe="<mailto:x>")
        self.mail("'Bea Ek' via Jobs <jobs@kiln.example>", "Application: Baker", LONG, self.cv("Bea Ek"), Reply_To="Bea Ek <bea@x.example>")
        self.mail("Dan Ek <dan@x.example>", "Baker", LONG, self.cv("Dan Ek"), List_Id="bakers <bakers.example>")
        self.mail("Indeed <noreply@indeedemail.com>", "New application: Baker", "Eli Ek applied to Baker.", self.cv("Eli Ek"), Auto_Submitted="auto-generated", Reply_To="Eli Ek <eli@x.example>")
        self.mail("LinkedIn <jobs-listings@linkedin.com>", "You have a new application for Baker", "Fay Ek has applied to your job.\nfay@x.example", self.cv("Fay Ek"), Precedence="bulk")
        self.mail("Gil Ek <gil@x.example>", "Out of office work wanted, applying for Baker", LONG, self.cv("Gil Ek"))
        self.mail("Kiln website <wordpress@kiln.example>", "New application for Baker", "Name: Cal Ek\nEmail: cal@x.example\nI would like to apply.", Reply_To="cal@x.example")
        self.mail("Kiln website <wordpress@kiln.example>", "Form", "Name: Hal Ek\nEmail: hal@x.example\nPosition: Baker\nI would like to apply.")
        o, L = self.look()
        self.assertEqual([(e["do"], e["name"], e["email"]) for e in L], [("file" if n not in "CalHal" else "ask", n + " Ek", n.lower() + "@x.example") for n in "Ann Bea Dan Eli Fay Gil Cal Hal".split()], o)

    def test_noise_is_still_noise(self):
        self.mail("News <n@list.example>", "Hiring tips", "Read on", List_Unsubscribe="<mailto:x>")
        self.mail("Bo <bo@x.example>", "Out of office: Baker", "Away", Auto_Submitted="auto-replied")
        self.mail("Bo <bo@x.example>", "Automatic reply: Baker", "Away")
        self.mail("Ada Berg <ada@kiln.example>", "Baker rota", "See you at six.")
        self.mail("Ada Berg <ada@kiln.example>", "Accepted: Interview", "")
        self.assertEqual({e["do"] for e in self.look()[1]}, {"skip"})

    def test_probably_not(self):
        self.mail("Kim <accounts@v.example>", "Invoice 4411", "Please find our invoice attached.", ("inv.pdf", SCAN))
        self.mail("Kim Sales <kim@v.example>", "Flour", "We supply flour to bakeries. Our prices are low.")
        self.mail("Tor Lie <tor@x.example>", "Hello", "I have done invoices for ten years and want to work for you.", self.cv("Tor Lie"))
        o, L = self.look()
        self.assertEqual([e.get("unlikely", False) for e in L], [True, True, False], o)
        self.assertRegex(o, "ASK Tor Lie(.|\n)*Probably not applications(.|\n)*ASK Kim, \"Invoice 4411\"\n2. ASK Kim Sales")
        self.H("inbox", "--save", "--by", "ada")
        self.assertRegex(self.H("today"), "Tor Lie(.|\n)*2 messages from strangers, probably not applications")

    def test_the_team_is_not_a_mail_provider(self):
        for d in ("hotmail.co.uk", "yahoo.co.uk", "btinternet.com", "sky.com", "talktalk.net", "virginmedia.com", "gmx.at", "web.de", "orange.fr", "me.com", "qq.com"):
            self.assertTrue(sorting.personal(d), d)
        for d in ("kiln.example", "mail.kiln.co.uk", "home-bakery.com", "skylark.com"):
            self.assertFalse(sorting.personal(d), d)
        self.H("team", "add", "Odd2 Li <odd@sky.com>", "Kim Lo <kim@sky.com>", "Pat Ro <pat@solo.example>", "Eve One <eve@pair.example>", "Eve Two <eva@pair.example>")
        self.H("config", "website=https://www.kiln-bread.example/jobs")
        b = hire.Book(self.d)
        self.assertEqual([inbox.ours(b, a) for a in ("odd@sky.com", "ann@sky.com", "x@solo.example", "x@pair.example", "x@kiln.example", "x@mail.kiln-bread.example", "", "x@notkiln.example")], [True, False, False, True, True, True, False, False])

    # ---- 3: strangers

    def test_plain_words(self):
        for i, s in enumerate(("Are there any jobs going at your place?", "I'd love to join your team", "Hola, quiero trabajar con ustedes.", "Guten Tag, hiermit bewerbe ich mich als Bäcker.", "Bonjour, je souhaite postuler.", "I baked for Fram for six years. Call me.", "Hi")):
            self.mail(f"Ann Ek <a{i}@x.example>", "Hello", s)
        o, L = self.look()
        self.assertEqual({(e["do"], e.get("unlikely")) for e in L}, {("ask", None)}, o)

    def test_a_picture_of_a_resume(self):
        e = self.one("Jon Ek <jon@x.example>", "Baker", "Please see attached. Thanks, Jon", ("resume.jpg", JPG), ("logo.png", JPG))
        self.assertRegex(e["why"], r"can't be read here: resume.jpg\. .*resume_text")
        self.assertIn("That is all", self.edit(do="file", resume_text=self.f("w.txt", CV.format("Jon Ek", ""))))
        self.assertIn("rye", self.H("read", "jon"))
        self.assertIn("winmail.dat", self.one("Kai Ek <kai@x.example>", "Baker", "Please see attached", ("winmail.dat", JPG))["why"])

    # ---- 4: more than one person or job

    def test_two_jobs(self):
        e = self.one("Fay Ek <fay@x.example>", "Baker, and Cashier too", LONG, self.cv("Fay Ek"))
        self.assertEqual((e["do"], sorted(e["job"])), ("ask", ["baker", "cashier"]))
        o = self.edit(do="file")
        b = hire.Book(self.d)
        self.assertEqual(sorted(x["job"] for x in b.apps.values() if x["who"] == "fay-ek"), ["baker", "cashier"], o)
        self.assertEqual(len(b.person("fay")["papers"]), 2)
        e = self.one("Gus Ek <gus@x.example>", "Hello", "I'd like to apply for both your vacancies.", self.cv("Gus Ek"))
        self.assertEqual((e["do"], len(e["job"])), ("ask", 3))
        self.H("status", "cashier", "closed", "--by", "ada")
        self.assertRegex(self.edit(do="file"), "NOT FILED Gus Ek: Cashier is filled or closed")
        self.assertNotIn("gus-ek", hire.Book(self.d).people)

    def test_two_jobs_for_a_shared_name(self):
        self.one("Liv Moe <liv2@x.example>", "Baker and Cashier", LONG + " I would like to apply for both jobs.", self.cv("Liv Moe"))
        self.edit(do="file", job=["baker", "cashier"], someone_else=True, email="")
        b = hire.Book(self.d)
        self.assertEqual(sorted(b.people), ["liv-moe", "liv-moe-2"])
        self.assertEqual(len(b.of_who["liv-moe-2"]), 2)

    def test_what_someone_used_to_be(self):
        self.assertEqual(self.one("Ann Ek <ann@x.example>", "Cashier", LONG + " I have worked as a baker for six years.", self.cv("Ann Ek"))["do"], "file")

    def test_whose_is_it(self):
        for who, words, *files in (("Gail Ek", "My son Tom Ek would like to apply for the baker job. His resume is attached.", self.cv("Tom Ek")), ("Hal Ek", LONG, self.cv("Hal Ek", "Hal resume.txt"), self.cv("Ida Ek", "Ida resume.txt")),
                                   ("Ann Lie", LONG, ("Tom Ek resume.pdf", b"%PDF-1.4 no words " * 9)), ("Ann Lie", LONG, self.cv("Tom Ek"))):
            e = self.one(f"{who} <p{self.n}@x.example>", "Baker", words, *files)
            self.assertEqual(e["do"], "ask", (who, e))
        self.assertIn("Tom Ek", e["why"])
        for who, f in (("Jon Smith", self.cv("Jonathan Smith")), ("Wei Wang", self.cv("Wang Wei")), ("Ann Ek", self.cv("Head Baker")), ("Bea Ek", self.cv("Professional Summary", "Resume Oslo 2026.txt")), ("Åse Dahl", self.cv("ASE DAHL")), ("Bob Lie", ("cv.txt", "Robert Lie\nq@x.example\nBaked rye for a shop.\n"))):
            e = self.one(f"{who} <{'q' if who == 'Bob Lie' else 's' + str(self.n)}@x.example>", "Baker", LONG, f)
            self.assertEqual(e["do"], "file", (who, e))

    def test_ordinary_letters_are_simply_filed(self):
        for i, (s, w) in enumerate((("Baker", "My wife and I moved here last year. For six years I served our customers and sold our products."), ("Baker", "I heard about the job from my friend Tom, and my son could not be prouder."), ("Baker", "I handled invoice processing for our platform team."),
                                    ("Baker", "My last role was with a recruitment agency as a temp."), ("Baker", "I'm a support worker looking for a change."), ("Baker", "Unsubscribe me from the old list please, but do consider my application."), ("Baker", "I am a cashier now, and want to become a baker."))):
            self.mail(f"Ann Ek <a{i}@x.example>", s, w + " My resume is attached.", self.cv("Ann Ek"))
        o, L = self.look()
        self.assertEqual({e["do"] for e in L}, {"file"}, o)
        self.assertEqual(sorted(self.one("Ann Ek <z@x.example>", "Driver or Baker", "Either is fine", self.cv("Ann Ek"))["job"]), ["baker", "part-time-driver"])
        self.H("job", "-", "--by", "ada", data=dict(ONE, title="Night Baker"))
        self.assertEqual(sorted(self.one("Ann Ek <y@x.example>", "Baker (night)", "Hi", self.cv("Ann Ek"))["job"]), ["baker", "night-baker"])

    def test_big_mail_is_quick(self):
        import time
        t = time.time()
        for i, w in enumerate(("Ann Ek " * 30000, "Name: " * 30000, "\n" * 100000 + "a:" * 50000, "On 1 " * 40000)):
            self.js({"id": f"b{i}", "subject": "Fwd: Baker", "plaintextBody": w}, name=f"b{i}.json")
        self.js({"id": "h", "htmlBody": "<blockquote>" * 2000 + "x" + "</blockquote>" * 2000}, name="h.json")
        self.look()
        self.assertLess(time.time() - t, 20)

    # ---- 5, 6: what wasn't read

    def test_not_fetched(self):
        self.js({"id": "A1", "sender": "Liv Moe <liv@x.example>", "plaintextBody": "Here is my certificate.", "attachments": [{"filename": "cert.pdf"}]}, {"id": "B2", "plaintextBody": LONG, "attachmentIds": ["z"]}, {"messageId": "C3", "from": "Bo Ek <bo@x.example>", "plaintextBody": LONG})
        o, L = self.look()
        self.assertEqual([(e["mail"], bool(e.get("fetch"))) for e in L], [("A1", True), ("B2", True), ("C3", False)], o)
        self.assertEqual(L[0]["who"], "liv-moe")

    def test_says_what_it_passed_over(self):
        os.makedirs(os.path.join(self.m, "sub"))
        for f, w in (("one.msg", "x"), ("sub/a.eml", "From: a@x.example\nSubject: Baker\n\nHello"), ("bad.json", "{"), ("odd.json", '{"from": "a@x.example", "snippet": "I apply"}'), ("none.json", '{"messages": []}')):
            with open(os.path.join(self.m, f), "w") as h:
                h.write(w)
        self.mail("Ann Ek <ann@x.example>", "Baker", LONG, self.cv("Ann Ek"))
        o = self.H("inbox", self.m, "--upto", "2027-01-14T07:00Z")
        for w in ("NOT READ one.msg", "NOT READ the folder sub", "NOT READ bad.json", "NOT READ odd.json", "doesn't count as a full look", "FILE Ann Ek"):
            self.assertIn(w, o)
        self.assertNotIn("none.json", o)
        self.H("inbox", "--save", "--by", "ada")
        self.assertIn("not been looked at", self.H("inbox", "--since"))
        o = self.H("inbox", self.m, "--auto", "--upto", "2027-01-14T07:00Z", "--by", "ada")
        self.assertRegex(o, "Not read, so somebody may have applied in it: .*a .msg file")

    def test_forwards_in_other_languages(self):
        for i, h in enumerate(("Von: Tia Holm <tia@x.example>\nGesendet: Montag\nAn: Ada\nBetreff: Baker", "De : Tia Holm <tia@x.example>\nEnvoyé : lundi\nÀ : Ada\nObjet : Baker", "De: Tia Holm <tia@x.example>\nEnviado: lunes\nPara: Ada\nAsunto: Baker", "**From:** Tia Holm <[tia@x.example](mailto:tia@x.example)>\n**Sent:** Monday\n**To:** Ada\n**Subject:** Baker")):
            e = self.one("Ada Berg <ada@kiln.example>", ("WG: Baker", "TR: Baker", "RV: Baker", "Fw: Baker")[i], "Siehe unten\n\n" + h + "\n\nI would like to apply for the job", self.cv("Tia Holm"))
            self.assertEqual((e["do"], e["name"], e["email"]), ("file", "Tia Holm", "tia@x.example"), h)
        e = self.one("Ada Berg <ada@kiln.example>", "Fw: Baker", "From: Ria Holm\nSent: Monday\nTo: Ada\nSubject: Baker\n\nI'd like to apply")
        self.assertEqual((e["do"], e["name"], e["email"]), ("ask", "Ria Holm", ""))
        self.assertEqual(self.one("Ada Berg <ada@kiln.example>", "Fw: hello", "see this")["do"], "ask")
        self.assertEqual(self.one("Ada Berg <ada@kiln.example>", "a neighbour", "My neighbour wants the baker job, her number is 555 0100")["do"], "ask")

    def test_folders_named_after_ids(self):
        for i, d in (("AAMk/x+Q=", "AAMkxQ="), ("AAMkyQ=", "AAMkyQ_"), ("AAMkzQ==", "AAMkzQ"), ("<a@b>", "a@b"), ("AAMkwQ=", "AAMkwQ%3D"), ("AAMk-_v=", "AAMk-_v=")):
            os.makedirs(os.path.join(self.m, d))
            with open(os.path.join(self.m, d, "cv.txt"), "w") as f:
                f.write(CV.format("Ann Ek", ""))
            self.js({"id": i, "plaintextBody": LONG, "attachments": [{"filename": "cv.txt"}]})
            self.assertEqual([e["do"] for e in self.look()[1]], ["file"], i)
        with open(os.path.join(self.t, "secret.txt"), "w") as f:
            f.write("not yours")
        for i in ("..", ".", "...", "../..", "=", "/.."):
            self.assertEqual(inbox.from_json({"id": i, "subject": "x", "from": "a@x.example"}, self.m, hire)["files"], [], i)

    # ---- 7

    def test_same_as_and_skip_to_file(self):
        self.one("Olivia Moe <liv9@x.example>", "Baker", LONG, self.cv("Olivia Moe"))
        self.edit(do="file", same_as="liv-moe")
        self.assertEqual(list(hire.Book(self.d).people), ["liv-moe"])
        e = self.one("Pat Oven <pat@x.example>", "Hello", "I sell ovens, but would bake for you. Book a demo.")
        self.assertEqual(e["do"], "ask") if e["do"] != "skip" else None
        self.edit(do="file", job="cashier")
        self.assertIn("would bake for you", slurp(os.path.join(self.d, "papers", "pat-oven", "letter-1.txt")))
        self.one("Ann Ek <ann@x.example>", "Baker", LONG, ("cv.pdf", SCAN))
        self.edit(do="file", resume_text=self.f("w.txt", CV.format("Ann Ek", "")))
        self.assertIn("nobody else likes", slurp(os.path.join(self.d, "papers", "ann-ek", "letter-1.txt")))

    # ---- 8

    def test_no_ai_wherever_it_stands(self):
        cv, no = self.cv("Lea Ek"), "Please do not use AI to read this."
        for s, w, f, h in (("Baker", "_______________\n" + LONG + "\n" + no, cv, False), ("Baker - no AI please", LONG, cv, False), ("Baker", LONG, ("cv.txt", cv[1] + no), False), ("Baker", LONG + "\n-- \nLea\n" + no, cv, False),
                           ("Baker", f"<blockquote>Hi, <blockquote>we are hiring</blockquote></blockquote><p>I want to apply. {no}</p>", cv, True), ("Baker", "<table><tr><td>I apply for the job. Please use no</td><td>AI</td></tr></table>", cv, True)):
            e = self.one(f"Lea Ek <lea{self.n}@x.example>", s, w, f, html=h)
            self.assertEqual((e["do"], e.get("by_hand")), ("file", True), w)
        with open(os.path.join(self.m, "z.eml"), "w") as f:
            f.write("From: Zoe Ek <zoe@x.example>\nSubject: Baker\nMessage-ID: <z>\nMIME-Version: 1.0\nContent-Type: multipart/alternative; boundary=b\n\n--b\nContent-Type: text/plain\n\nYour mail program cannot show this.\n--b\nContent-Type: text/html\n\n<p>I would like to apply. " + no + "</p>\n--b--\n")
        e = next(e for e in self.look()[1] if e["mail"] == "<z>")
        self.assertTrue(e["by_hand"] and "like to apply" in e["text"])
        # what we wrote to them is not their wish
        self.assertNotIn("by_hand", self.one("Liv Moe <liv@x.example>", "Re: Baker", "Yes.\n\nOn Mon, 11 Jan 2027 at 09:00, Ada Berg\nwrote:\n\nTell us if you want no AI. Please do not use AI yourself."))

    # ---- 9

    def test_which_job(self):
        self.H("job", "-", "--by", "ada", data=dict(ONE, title="Shift Co-ordinator"))
        for s, w, j in (("Hello", "I would like to apply for the driver job", "part-time-driver"), ("Driver", "Hi", "part-time-driver"), ("Shift coordinator", "Hi", "shift-co-ordinator"), ("Hello", "Applying as a baker", "baker"), ("Hello", "I want the job", None)):
            self.assertEqual(self.one(f"Ann Ek <a{self.n}@x.example>", s, w, self.cv("Ann Ek"))["job"], j, (s, w))

    def test_a_second_message_in_the_same_batch(self):
        self.mail("Ann Ek <ann@x.example>", "Baker", LONG, self.cv("Ann Ek"))
        self.mail("Ann Ek <ann@x.example>", "Re: Baker", "I forgot to say that I can start on Monday.")
        o, L = self.look()
        self.assertEqual([e["do"] for e in L], ["file", "note"], o)
        self.H("inbox", "--save", "--by", "ada")
        self.assertIn("Monday", self.notes("ann")[0]["text"])

    def test_agencies_and_helpers(self):
        self.assertIn("agency", self.one("Kim Lo <kim@x.example>", "Baker", "I'm a recruiter with a strong baker for you. Our fee is 15%.", self.cv("Jon Ro"))["why"])
        self.assertIn("helps people", self.one("Sam Li <sam@gov.example>", "Baker", "I am a work coach at Jobcentre Plus and my client Tom Ek would like to apply for the baker job. He has six years.", self.cv("Tom Ek"))["why"])

    def test_a_question_gets_an_answer(self):
        self.assertIn("They ask", self.H("inbox", self.m) if self.mail("Ann Ek <ann@x.example>", "Baker", LONG + " What does it pay, and when would I start?", self.cv("Ann Ek")) is None else "")
        self.H("inbox", "--save", "--by", "ada")
        self.assertRegex(self.H("today"), "Ann Ek, Baker: on 2027-01-12.*What does it pay")
        self.assertNotIn("question", self.one("Bo Ek <bo@x.example>", "Baker", "Looking for a hard worker? Here I am. How are you?", self.cv("Bo Ek")))

    # ---- 10

    def test_one_bad_message_does_not_stop_the_rest(self):
        import io, zipfile
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w", 8) as o:
            o.writestr("word/document.xml", "<w>" + "baker " * 200 + "</w>")
        w = bytearray(z.getvalue())
        i = w.find(b"word/document.xml") + 20
        w[i:i + 20] = bytes(c ^ 0x55 for c in w[i:i + 20])
        self.mail("Bo Ek <bo@x.example>", "Baker", LONG, ("cv.docx", bytes(w)))
        for d in ("Mon, 01 Jan 0001 00:00:00 +1400", "Fri, 31 Dec 9999 23:59:59 -1200", "Tue, 12 Jan 2044 10:00:00 +0100", "99"):
            self.mail(f"Cy Ek <cy{self.n}@x.example>", "Baker", LONG, self.cv("Cy Ek"))
            p = os.path.join(self.m, f"{self.n:02}.eml")
            with open(p, "rb") as f:
                x = f.read()
            with open(p, "wb") as f:
                f.write(x.replace(b"Tue, 12 Jan 2027 10:00:00 +0100", d.encode()))
        with open(os.path.join(self.m, "y.eml"), "wb") as f:
            f.write(b"From: =?x?b?//?=\nSubject: Baker, S\xf8knad\nContent-Type: text/plain; charset=\"x\x00y\"\n\nI apply")
        self.js({"id": "1", "sender": "a1@x.example", "date": "99999999999999999999", "plaintextBody": LONG}, {"id": "2", "sender": "a2@x.example", "date": "2027-01-13T10:00:00.1234567Z", "subject": "\ud83d Baker", "plaintextBody": LONG}, {"id": "3", "sender": "a3@x.example", "attachments": 7, "plaintextBody": LONG})
        self.mail("Ann Ek <ann@x.example>", "Baker", LONG, self.cv("Ann Ek"))
        o, L = self.look()
        self.assertEqual([e["name"] for e in L if e["do"] == "file"], ["Ann Ek"], o)
        self.assertEqual(sum("the day they applied" in e["why"] for e in L), 6, o)
        self.assertEqual(len(L), 10, o)
        self.assertIn("Søknad", o)
        self.assertIn("damaged", next(e["why"] for e in L if e["name"] == "Bo Ek"))
        for e in L:
            if e["name"] == "Bo Ek":
                e["do"] = "file"
        with open(os.path.join(self.d, ".mail", "plan.json"), "w") as f:
            json.dump(L, f)
        self.assertRegex(self.H("inbox", "--save", "--by", "ada"), "NOT FILED Bo Ek(.|\n)*Added ann-ek")

    # ---- 11

    def wrote(self, **k):
        self.mail("Liv Moe <liv@x.example>", "Re: Baker", "When will I hear?", date="Mon, 11 Jan 2027 10:00:00 +0100")
        self.mail("Ada Berg <ada@kiln.example>", "Re: Baker", "Thank you for coming. " + k.pop("words", "We will call on Friday."), To="x", **k) if k else None

    def sent(self, words, day="2027-01-13", i="s1", **k):
        self.js(dict({"id": i, "sender": "ada@kiln.example", "toRecipients": ["liv@x.example"], "subject": "Re: Baker", "date": day + "T09:00:00Z", "plaintextBody": words, "labelIds": ["SENT"]}, **k), name=i + ".json")

    def test_mail_you_sent(self):
        self.mail("Liv Moe <liv@x.example>", "Re: Baker", "When will I hear?", date="Mon, 11 Jan 2027 10:00:00 +0100")
        self.H("inbox", self.m, "--auto", "--by", "ada")
        self.assertIn("no answer kept", self.H("today"))
        self.sent("We will call on Friday.")
        self.sent("Hi Bo", i="s2", toRecipients=["bo@x.example"])
        o, L = self.look()
        self.assertRegex(o, "SENT to Liv Moe on 2027-01-13(.|\n)*SKIP(.|\n)*1 that you sent")
        self.H("inbox", "--save", "--by", "ada")
        self.assertEqual([n["kind"] for n in self.notes()], ["received", "sent"])
        self.assertNotIn("no answer kept", self.H("today"))
        self.sent("An older one.", "2027-01-08", "s3")  # fetched late, it answers nothing that came after it
        self.mail("Liv Moe <liv@x.example>", "Re: Baker", "And the pay?", date="Wed, 13 Jan 2027 12:00:00 +0100")
        self.H("inbox", self.m, "--auto", "--by", "ada")
        self.assertIn("And the pay?", self.H("today"))

    def test_an_eml_you_sent_and_one_kept_by_hand(self):
        self.H("note", "liv", "We will call on Friday.", "--kind", "sent", "--on", "2027-01-12", "--by", "ada")
        m = os.path.join(self.m, "s.eml")
        with open(m, "w") as f:
            f.write("From: Ada Berg <ada@kiln.example>\nTo: Liv Moe <liv@x.example>\nCc: jobs@kiln.example\nSubject: Re: Baker\nDate: Tue, 12 Jan 2027 10:00:00 +0100\nMessage-ID: <s@x>\n\nWe will call on Friday.\n")
        self.assertEqual(self.look()[1][0]["do"], "sent")
        self.H("inbox", "--save", "--by", "ada")
        self.assertEqual(len(self.notes()), 1)
        self.assertEqual(self.look()[1], [])

    def no_to_liv(self):
        self.H("close", "liv", "--as", "rejected", "--must", "early", "--why", "Has never started a shift at three in the morning", "--read-by", "Ada", "--by", "ada")
        self.sent("We have gone with someone else.", "2027-01-14")

    def test_was_that_the_no(self):
        self.no_to_liv()
        o, L = self.look()
        self.assertRegex(o, "ASK Liv Moe.*after turning them down. Was that the no")
        self.assertIsNone(hire.Book(self.d).app("liv", closed=True)["told"])
        self.edit(do="told")
        self.assertEqual(hire.Book(self.d).app("liv", closed=True)["told"], "2027-01-14")
        self.assertEqual(self.notes()[-1]["kind"], "sent")

    def test_was_that_the_no_with_nobody_there(self):
        self.no_to_liv()
        o = self.H("inbox", self.m, "--auto", "--by", "ada")
        self.assertRegex(o, r"Kept what you wrote to \(1\)\n  Liv Moe\. .*told liv-moe--baker")
        self.assertIsNone(hire.Book(self.d).app("liv", closed=True)["told"])
        self.assertEqual(self.notes()[-1]["kind"], "sent")


for t in [t for t in dir(Mail) if t.startswith("test_")]:  # those run in test_inbox
    setattr(More, t, None)
del Mail

if __name__ == "__main__":
    unittest.main()
