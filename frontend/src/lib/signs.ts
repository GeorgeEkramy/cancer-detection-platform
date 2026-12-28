/**
 * Warning signs of cancer, adapted from the National Cancer Institute's "Symptoms of Cancer"
 * (https://www.cancer.gov/about-cancer/diagnosis-staging/symptoms). When a stroke or a fit needs an ambulance is
 * from the Centers for Disease Control and Prevention (https://www.cdc.gov/stroke/signs-symptoms/ and
 * https://www.cdc.gov/epilepsy/first-aid-for-seizures/). Read on 28 December 2026.
 */
import { msg } from "../i18n";

export interface Sign {
  id: string;
  text: string;
  /** Said at once when ticked: this one can be an emergency. */
  urgent?: string;
}

const sign = (id: string, text: string, urgent?: string): Sign => ({ id, text, ...(urgent && { urgent }) });

export const SIGNS: { group: string; items: Sign[] }[] = [
  {
    group: msg("Whole body"),
    items: [
      sign("tired", msg("Tiredness that is severe and lasts")),
      sign("fever", msg("Fever or night sweats with no known reason")),
      sign("weight", msg("Weight gain or loss with no known reason")),
      sign("bleeding", msg("Bleeding or bruising with no known reason")),
      sign("lump", msg("A lump or swelling anywhere, such as the neck, armpit, belly or groin")),
    ],
  },
  {
    group: msg("Breast"),
    items: [
      sign("breast-lump", msg("A lump or firm feeling in the breast or under the arm")),
      sign("nipple", msg("A change in the nipple, or fluid from it")),
      sign("breast-skin", msg("Breast skin that is itchy, red, scaly, dimpled or puckered")),
    ],
  },
  {
    group: msg("Bladder and bowel"),
    items: [
      sign("urine-trouble", msg("Trouble or pain when passing urine")),
      sign("urine-blood", msg("Blood in the urine")),
      sign("stool-blood", msg("Blood in the stool")),
      sign("bowel", msg("A change in how your bowels usually work")),
    ],
  },
  {
    group: msg("Eating"),
    items: [
      sign("heartburn", msg("Heartburn or indigestion that does not go away")),
      sign("swallow", msg("Trouble swallowing")),
      sign("belly", msg("Belly pain")),
      sign("sick", msg("Feeling or being sick")),
      sign("appetite", msg("A change in appetite")),
    ],
  },
  {
    group: msg("Chest, voice and mouth"),
    items: [
      sign("cough", msg("A cough or hoarse voice that does not go away")),
      sign("patch", msg("A white or red patch on the tongue or in the mouth")),
      sign("lip", msg("Bleeding, pain or numbness in the lip or mouth")),
    ],
  },
  {
    group: msg("Skin"),
    items: [
      sign("skin-lump", msg("A skin-coloured lump that bleeds or turns scaly")),
      sign("mole", msg("A new mole, or a mole that has changed")),
      sign("sore", msg("A sore that does not heal")),
      sign("jaundice", msg("Yellow skin or eyes")),
    ],
  },
  {
    group: msg("Head and senses"),
    items: [
      sign("headache", msg("Headaches")),
      sign("fit", msg("Fits or seizures"), msg("If it is the first fit ever, or it lasts more than 5 minutes, call your emergency number now.")),
      sign("sight", msg("Changes in sight or hearing")),
      sign("face", msg("Drooping of one side of the face"), msg("If it came on suddenly, call your emergency number now: it can be a stroke.")),
    ],
  },
];
