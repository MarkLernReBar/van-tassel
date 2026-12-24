import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_hire
import noai

ASKS = """Please keep my application away from AI tools.
I'd appreciate it if a human reviewed my resume rather than an AI.
Kindly don't feed my CV into ChatGPT or anything like it.
I do not consent to automated screening of my application.
Could someone actually read this themselves? I don't trust AI to judge people.
Under GDPR Article 22 I object to any automated decision-making about me.
Please make sure a real person goes through my application.
No robots please, I would like a person to see this.
I'm not comfortable with artificial intelligence reading my details.
Please exclude my resume from any AI screening.
I ask that AI not be used to evaluate me.
Please refrain from using AI on my application.
AI should not be used on my resume.
I would prefer that my materials be reviewed by a human.
Humans only, please.
My one request: keep AI out of this.
I want to opt out of the AI review.
Please have someone on your team review this personally instead of running it through software.
I'd like my application to be handled manually, by hand.
Leave the machine learning out of it, thanks.
Please avoid AI when looking at my application.
I refuse to have a computer screen my resume.
Is it possible to skip the AI and have the owner look at it?
Not for use with AI systems or LLMs.
No AI please
please handle my application without A.I.
I’d rather not have AI read this
Please don’t let an algorithm decide on my application.
If you use software to sort applications, please leave mine out of it. I do not want a machine to judge me.
Human review only.
I hope a real person reads my letter.
I don't want my CV put into ChatGPT.
Bitte keine KI verwenden, um meine Bewerbung zu prüfen.
Ich möchte, dass meine Bewerbung von einem Menschen gelesen wird.
Ich widerspreche der automatisierten Verarbeitung meiner Daten.
Bitte lesen Sie meine Unterlagen ohne künstliche Intelligenz.
Por favor, no usen inteligencia artificial con mi solicitud.
Prefiero que una persona lea mi currículum.
No autorizo que una IA evalúe mi candidatura.
Merci de ne pas utiliser d'IA pour lire ma candidature.
Je souhaite que mon CV soit lu par un humain.
Je refuse tout traitement automatisé de mes données.
I'd be grateful if this wasn't run through any AI.
Please don't let a robot read this.
I would rather a person looked at this than a computer.
Not happy for AI to be used here, sorry.
Can a human being please review this?
I prefer not to be assessed by algorithms.
Please keep this between humans.
I'm opting out of AI screening.
Please do not process my data using automated systems.
I'd rather you didn't use AI.
I do not give permission for my resume to be uploaded to any AI tool.
Please don't put this through an ATS.
This application is for human eyes only.
I want a real human to read it.
Please, no chatbots.
I'd like to request a manual review.
I don't want to be judged by a machine.
AI must not process my personal data.
Please have a person, not a program, read my resume.
I withhold consent for AI processing.
No artificial intelligence, please
If possible I'd like someone to read this in person, not software.
I am against AI being used in hiring, so please don't use it on me.
Don't use AI on this.
do not use ai
I object to my data being processed by AI
My CV should be read by people, not AI.
Please ensure no AI tools are used in assessing my application.
Please turn off any AI before you open my resume.
I trust you will read this yourself and not hand it to AI.
Request: non-AI review
Bitte ohne KI prüfen
Keine automatisierte Auswertung bitte
Ich möchte nicht, dass eine KI meine Bewerbung liest.
Nada de inteligencia artificial, por favor
No quiero que una máquina lea mi CV
Sans IA s'il vous plaît
Je ne veux pas que ma candidature soit analysée par une intelligence artificielle.
Exclude me from automated decision making.
Please respect my wish for a human reader.""".split("\n")
INNOCENT = """I built AI systems for a bakery chain.
Shipped weekly for ten years without an automated test.
I spent three years at a startup with no AI budget.
Our shop did not use any AI tools.
I would like a person to look up to.
I wrote this without ChatGPT.
I have never worked with AI but am keen.
I work on AI systems
I built this with no help, AI or otherwise
I use AI daily
I have no degree. AI is my hobby
I led human resources for a shop of forty people, and I would like to apply.
I was the only person on the night shift, and I read every order twice.
I am not a software engineer, but please consider my application.
Machine learning engineer. Built models that do not need labelled data.
Reviewed 300 applications by hand each spring.
I am a people person, and I look forward to hearing from you.
Please do not hesitate to call me about my AI work.
Please note that I have no AI experience.
Automated the ordering, so nobody had to count flour by hand.
I can run the till without a computer.
J'ai six ans d'expérience et je n'ai pas peur du travail de nuit.
Ich habe keine Angst vor Maschinen und backe seit zehn Jahren.
No tengo experiencia con ordenadores, pero aprendo rápido.
I looked after a real person's estate, and never missed a payment.
I would like to apply for the job. I have not baked since school, but the machine at my last shop was the same as yours.
I do not use AI in my writing.
My thesis asked whether AI should replace human judgement.
I have managed people and read more spreadsheets than I can count.
Please find my resume attached. I am not afraid of machines or hard work.
I would like to work with people, not computers.
I have never missed a shift, and my last manager will tell you so. Please call him.
I am looking for a job where I can use my computer skills without a long commute.
Please consider my application. I have no experience with bread slicing machines, but I learn fast.
I would like someone to call me back, please.
My resume was made without a computer, sorry about the handwriting.
I operated the dough machine and never had an accident.
Please look at my resume; I am a real people person.
I worked by hand for years, please see my resume.
I managed an automated warehouse with no accidents.
I am a human being with a sense of humour.
Can someone tell me when the job starts?
Could someone please read my letter and tell me if you got it?
I would love to help a real person every day rather than sit at a desk.
Built software that lets people read bills without an app.
I can start Monday, no problem. I use the till software every day.
Led AI projects at two firms; I would like to bring that to you.
Could you tell me if I should bring a paper copy of my resume?
Our software team did not have a designer, so I did that.
I do not drive, but I would like to be considered for the baker job.
I'd like to know if a person without a licence can apply.""".split("\n")
ENGINEER = """Ada Quill
Machine learning engineer

- Built an AI review tool that people read their contracts with, not without its faults
- Led a team of four. Trained language models on 2 TB of text without a cloud budget
- Automated screening of parts for a car maker; false alarms down from 9% to 2%
- Designed software so that no person had to read a log by hand

Skills
Python, AI safety, human factors, computer vision
"""


class NoAI(unittest.TestCase):
    def test_asked(self):
        self.assertEqual([s for s in ASKS if not noai.asks("Hello, I would like to apply for the baker job. My resume is attached. " + s + " Thank you.")], [])
        self.assertEqual([s for s in ASKS if not noai.asks(s)], [])

    def test_innocent(self):
        self.assertEqual([s for s in INNOCENT if noai.asks(s)], [])
        self.assertFalse(noai.asks("\n".join(INNOCENT), True))
        self.assertFalse(noai.asks(ENGINEER, True))

    def test_in_a_resume(self):
        for s in ("I do not consent to AI reading this resume.", "Please do not\nuse AI on this.", "No AI"):
            self.assertTrue(noai.asks(ENGINEER + "\n" + s, True), s)


if __name__ == "__main__":
    unittest.main()
