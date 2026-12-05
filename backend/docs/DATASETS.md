# Dataset registry and review

Canonical registry: [`../ml/data/registry.yaml`](../ml/data/registry.yaml). It distinguishes local-prototype approval from pending and rejected candidates. Publisher license/provenance declarations are not independent legal certification. Dataset files are immutable by source revision/hash; raw copies are git-ignored.

| Dataset | Source/license claim | Size and fields | Intended use/status | Limitations/privacy |
| --- | --- | --- | --- | --- |
| Synthetic Indian Bank Transaction Narrations v3 | [Pinned Hugging Face revision](https://huggingface.co/datasets/Sumeetgpt/indian-transaction-categorization-synthetic/tree/8c1257ed776f74f83871a182ac06548efd8c1308); MIT | 970 rows, text/category, 21 labels | Approved local categorizer research; downloaded and hashed | Publisher says synthetic; generated merchant/template families; not representative |
| Duplicate Indian synthetic source | [Hugging Face](https://huggingface.co/datasets/Karthik-Eswar/indian-transaction-categorization-synthetic); MIT | Listing shows 810 rows, text/category | Rejected as duplicate | Not independent evidence |
| US Bank Transaction Categories | [Hugging Face](https://huggingface.co/datasets/DoDataThings/us-bank-transaction-categories); MIT | Listing reports 16,000 descriptions/categories | Pending; cross-domain experiment only | Synthetic US domain/label shift; exact files/license need review |
| RupeeRoast adaptation | [Hugging Face](https://huggingface.co/datasets/shreya-var/adaption-rupeeroast-indian-transactions); license unclear | Viewer reported 10,657 mixed-schema rows | Rejected pending provenance/license | Prompt/completion contamination risk and mixed multilingual data |
| Indian Bank Statements | [Hugging Face](https://huggingface.co/datasets/AgamiAI/Indian-Bank-Statements); Apache-2.0 declared | Synthetic business statement files; count/schema pending | Pending parser fixtures | Not personal categorization data |
| FinEE | [Hugging Face](https://huggingface.co/datasets/Ranjit0034/finee-dataset); Apache-2.0 declared | Publisher claims 152k+ samples and financial entities | Pending provenance/privacy | Real/synthetic status and sensitive fields unclear |
| MoneyVis | [Mendeley Data](https://data.mendeley.com/datasets/dnxtg6n4rv/1); CC BY 4.0 declared | Publisher describes 6,500 anonymized retail transactions over seven years with date/type/description/debit/credit/balance | Pending; not downloaded | Anonymization needs independent review; perhaps one account; “type” may not be spending category |
| Indian Banking Transactions 2019–2024 | Kaggle listing, CC0 claimed | Listing claims 550,000 records and generated fraud labels | Rejected for this task; not downloaded | Simple time/amount rules bake labels into features; lacks narration-category labels |

Kaggle, UCI, Hugging Face, GitHub, academic and government sources were considered. Only candidates with reviewable source, license, schema and provenance are retained. Google Dataset Search did not yield another candidate with a directly reviewable primary dataset card. No private financial data was scraped.
