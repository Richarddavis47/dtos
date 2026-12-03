# Trade search context trace

The baseline replay uses the production component and JavaScript bytes with controlled prepared league inputs. It produced the same request sequence at 320px and 390px.

| Operation | Baseline replay | Updated control |
| --- | --- | --- |
| Change Recommended to Rebuild and open Trade For | The shared draft strategy drove an immediate Rebuild request. | A separate workflow override leaves Trade For on the saved Retool in the fixture. Explicit Win Now and Find offers send `WIN NOW` and the Burrow fixture ID together. |
| Open Shop from a player or exact pick | The preload called generation after workspace readiness. | Workspace readiness shows the exact asset and the applicable goal. No generation request occurs until the button is pressed. |
| Change a Shop target | Adding a second draft asset left the first asset as the required search target. | Search target changes the explicit request field. Draft assets and their original order stay intact. |
| Change goal and target during an active request | One shared intent made later navigation and result attribution fragile. | The old browser request is aborted and its request identity no longer matches. A delayed old payload cannot repaint the newer search. |
| Review a previous result | The persisted Recommended result did not record a goal. | Retained results show the submitted exact context and carry the earlier-search qualification. An older record without a goal stays unknown. |

The request capture tests exercise the browser controls and canonical IDs. They use synthetic result bodies for timing and provenance checks. The full HTTP fixtures exercise the existing evaluator and resource guards with matched prepared inputs. Pricing, future pick tier resolution, ranking and bilateral admission continue to use the established source paths.
