# Regulatory notes

**This is not legal or regulatory advice.** It is the maintainers' reading of public documents, written so that a
hospital, a lawyer or a notified body knows where to start. Sources were read in December 2026. Rules and dates
change: check the current text.

## Where the project stands

EarlyLight has **no approval, registration or certification anywhere**: no CE mark, no Egyptian Drug Authority
registration, no quality management system, no risk management file, and no claim of conformity with any standard or
data protection law. It is open-source software for research and development.

## Is it a medical device?

The picture checks and survival estimates are meant to inform diagnosis and prognosis of cancer. Under the
[EU Medical Device Regulation 2017/745](https://eur-lex.europa.eu/eli/reg/2017/745/oj), software intended by its
maker for a medical purpose of that kind is within the definition of a medical device (Article 2(1)). The
Regulation's duties apply once somebody places it on the market or puts it into service.

### Likely class in the EU

Rule 11, as quoted in the European guidance
[MDCG 2019-11 rev. 1](https://health.ec.europa.eu/document/download/b45335c5-1679-4c71-a91c-fc7a4d37f12b_en)
(June 2025, not legally binding): software that provides information used to take decisions for diagnosis or therapy
is **class IIa**; **class IIb** if such a decision may cause a serious deterioration of health or a surgical
intervention; **class III** if it may cause death or irreversible deterioration.

Missing a cancer can lead to either, so our reading is that the checks should be expected to fall in **class IIb or
III**. Classes IIa and above need assessment by a notified body (Article 52). The class is decided from the intended purpose as written by
the manufacturer, so [intended use](intended-use.md) matters.

### EU AI Act

The Commission's
[questions and answers on the MDR and the AI Act (MDCG 2025-6)](https://health.ec.europa.eu/document/download/b78a17d7-e3cd-4943-851d-e02a2f22bbb4_en)
say that a medical device using AI is **high-risk** under Regulation (EU) 2024/1689 when it is a medical device (or a
safety component of one) **and** needs a notified body. That would cover these checks. The AI Act adds duties; it does
not change the device class.

Dates have moved. After the amendment known as the digital omnibus on AI, the Commission states that the rules for
high-risk AI built into products apply from **2 August 2028**
([announcement](https://digital-strategy.ec.europa.eu/en/news/ai-omnibus-enters-force), July 2026).

## Egypt

The regulator is the Egyptian Drug Authority (EDA). Two of its guidelines bear on software:

- [Unique Device Identification](https://edaegypt.gov.eg/media/v5ci5unc/5-gl-udi-1-_up-6-2026.pdf)
  (EDREX:GL.CAMD.005, version 2, 2026). It counts software in the definition of a medical device, defines *software as
  a medical device*, and says how such software carries an identifier, including on screen. Research-use and
  investigational devices are outside its scope.
- [Registration of locally manufactured medical devices without international quality certificates](https://edaegypt.gov.eg/media/mm3f3uf0/9-regulatory-guideline-of-registration-of-locally-manufactured-medical-devices-without-international-quality-certificates_up-2026.pdf)
  (EDREX:GL.CAMD.009, version 2, in effect from September 2025). Its technical file asks, for software, for the
  development method, life cycle, requirements and specifications, module tests and programming standard, software
  verification and validation through an accredited laboratory, and evidence of ISO 14971 risk management.

Which route applies to a given maker and product has to be confirmed with the EDA.

## Personal data

Egypt's [Personal Data Protection Law 151 of 2020](https://eg.andersen.com/wp-content/uploads/2026/02/Law-No.-151-of-2020.pdf)
(unofficial English translation) treats health and genetic data as **sensitive**. In summary:

- processing it needs a licence from the Personal Data Protection Center, and written, explicit consent unless a law
  permits it (Article 12);
- sending it abroad, or storing it there, needs a destination with adequate protection and the Center's licence or
  authorisation (Article 14).

Executive regulations were issued in November 2025 with a year to comply, which
[was reported](https://cms.law/en/are/legal-updates/egypt-s-pdpl-executive-regulations-issued-one-year-compliance-countdown-begins)
to end on 1 November 2026.

For this software that means: **do not put real patient data on a server, the public demo included**, until the
organisation responsible has its legal basis, licence and hosting place settled. Data protection law elsewhere, the
EU's GDPR included, is not covered in these notes.

## What would be needed before clinical use

A list of work, none of which is done:

| Work | Usual reference |
|---|---|
| A fixed intended purpose and a named legal manufacturer | MDR; EDA |
| Quality management system | ISO 13485 |
| Risk management file | ISO 14971 |
| Software life-cycle records | [IEC 62304](https://www.iso.org/standard/38421.html) |
| Usability engineering with real users | [IEC 62366-1](https://www.iso.org/standard/63179.html) |
| Clinical evaluation and local validation | [Validation plan](validation-plan.md) |
| Cybersecurity and data protection assessment, independent penetration test | [Threat model](security/threat-model.md) |
| Monitoring after release, incident reporting | MDR; EDA |
| AI-specific duties: data governance, logging, human oversight | AI Act |
