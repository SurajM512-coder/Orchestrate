# Evaluation

`python3 code/evaluation/main.py` judges `output.csv` together with the agent's traces and writes this file.
It rebuilds every number and every plan from the raw tables and imports nothing from the agent, so a bug in the agent's code cannot hide here.

| Stage | What is checked for each request |
| --- | --- |
| Evidence | The brief and every eligible placement were read, the finished test, named references and creatives were opened, every cited record exists, and nothing published after `as_of` was shown or cited |
| Reasoning | Spend, counts, costs, net values and limit checks match the records. Prices and rates in the prose have a source. A deck's claim is tested. One edit gets credit only if one thing changed. Proposed tests change one thing and are priced against the money left |
| Decision | Eligibility, ad, placement and shared caps, the secondary limit and the total hold. The best plan inside those limits is rebuilt and must equal the agent's. A test may be called invalid only if a batch ran outside it, and a handoff for two variants must approve exactly one |

- **PASS:** every check holds. **FAIL:** a check is broken, and the reason names it.
- **REVIEW:** the arithmetic holds, but a person should look. Sign-offs on images and video are judgement, so `reviewer.py` asks a stronger model (Gemini 3.8 Flash) which ads fit the signed requirement **without showing it the agent's answer**. A disagreement is reported here, not hidden.
- **Trust in the evaluator:** `test_evaluator.py` runs it on the 37 worked samples and on thousands of planted errors. See `evaluator_test.md`.
- **Tried and dropped:** a second model that graded finished answers. On an earlier run it approved all 4 sign-off mistakes we already knew about. The blind version, which never sees the answer, found all 4.
- **What it changed:** those mistakes led to the second model described in the README. The FAILs left below funded the same ad the blind reviewer chose, but the agent wrongly signed off both variants, so they stay FAIL.

**Limits.** No answer key exists for the scored requests, so PASS means "follows the records and rules", not "proven best". Excluded ads and exact wording rest on the agent's reading. Only sign-offs get a second opinion. Creative suggestions are checked for a real ad and source, not for taste. Image and video facts come from descriptions made once by Gemini.

## Result

| Verdict | Requests |
| --- | --- |
| PASS | 495 |
| REVIEW | 2 |
| FAIL | 3 |

## One verdict per request

| Request | Verdict | Reason | Agent steps (trace) |
| --- | --- | --- | --- |
| case_36 | PASS | Records, limits and best plan agree (ad_09 $125). | calculate > submit (case_36_x5.jsonl) |
| case_37 | PASS | Records, limits and best plan agree (ad_98 $65, ad_98 $35). | judge_evidence > calculate > submit x3 (case_36_x5.jsonl) |
| case_38 | PASS | Records, limits and best plan agree (ad_67 $145). | calculate > submit x2 (case_36_x5.jsonl) |
| case_41 | PASS | Records, limits and best plan agree (ad_147 $135). | judge_evidence > referee_test > calculate x2 > submit (case_36_x5.jsonl) |
| case_43 | PASS | Records, limits and best plan agree (ad_41 $160). | calculate > submit (case_36_x5.jsonl) |
| case_44 | PASS | Records, limits and best plan agree (ad_50 $125). | calculate > submit (case_44_x5.jsonl) |
| case_46 | PASS | Records, limits and best plan agree (ad_58 $135). | open_reference > calculate > submit (case_44_x5.jsonl) |
| case_47 | PASS | Records, limits and best plan agree (ad_162 $135). | referee_test > calculate > submit x2 (case_44_x5.jsonl) |
| case_48 | PASS | Records, limits and best plan agree (ad_160 $130). | referee_test > calculate > submit x2 (case_44_x5.jsonl) |
| case_49 | PASS | Records, limits and best plan agree (ad_72 $150). | calculate > submit (case_44_x5.jsonl) |
| case_50 | PASS | Records, limits and best plan agree (ad_01 $47, ad_05 $68). | calculate > plan_test x2 > submit (case_50_x5.jsonl) |
| case_52 | PASS | Records, limits and best plan agree (ad_71 $150). | referee_test > inspect_creative x2 > calculate x2 > submit x2 (case_50_x5.jsonl) |
| case_54 | PASS | Records, limits and best plan agree (ad_41 $150). | calculate > submit x2 (case_50_x5.jsonl) |
| case_55 | PASS | Records, limits and best plan agree (ad_47 $60). | calculate > submit x2 (case_50_x5.jsonl) |
| case_57 | PASS | Records, limits and best plan agree (ad_28 $145). | open_reference > calculate > submit x2 (case_50_x5.jsonl) |
| case_58 | PASS | Records, limits and best plan agree (ad_131 $120). | referee_test > calculate > submit x2 (case_58_x5.jsonl) |
| case_59 | PASS | Records, limits and best plan agree (ad_101 $135). | calculate x2 > submit (case_58_x5.jsonl) |
| case_60 | PASS | Records, limits and best plan agree (ad_71 $150). | calculate > submit (case_58_x5.jsonl) |
| case_61 | PASS | Records, limits and best plan agree (ad_64 $140). The blind reviewer also signs off ad_64. | inspect_creative x2 > calculate > submit x3 (case_58_x5.jsonl) |
| case_62 | PASS | Records, limits and best plan agree (ad_136 $62). | calculate > submit x3 (case_58_x5.jsonl) |
| case_63 | PASS | Records, limits and best plan agree (ad_28 $131). | calculate > submit (case_63_x5.jsonl) |
| case_64 | PASS | Records, limits and best plan agree (ad_132 $120). The blind reviewer also signs off ad_132. | inspect_creative x2 > calculate > submit x2 (case_63_x5.jsonl) |
| case_65 | PASS | Records, limits and best plan agree (ad_58 $135). | calculate > submit x2 (case_63_x5.jsonl) |
| case_67 | PASS | Records, limits and best plan agree (ad_124 $155). | calculate > submit x2 (case_63_x5.jsonl) |
| case_68 | PASS | Records, limits and best plan agree (ad_92 $125). | open_reference > calculate > submit (case_63_x5.jsonl) |
| case_70 | PASS | Records, limits and best plan agree (ad_92 $125). | calculate > submit (case_70_x5.jsonl) |
| case_71 | PASS | Records, limits and best plan agree (ad_200 $150). The blind reviewer also signs off ad_200. | referee_test > inspect_creative x2 > calculate > submit x2 (case_70_x5.jsonl) |
| case_72 | PASS | Records, limits and best plan agree (ad_85 $120). | open_reference > calculate > submit (case_70_x5.jsonl) |
| case_73 | PASS | Records, limits and best plan agree (ad_135 $125). | open_reference > judge_evidence > calculate > submit (case_70_x5.jsonl) |
| case_74 | PASS | Records, limits and best plan agree (ad_127 $160). | calculate > submit (case_70_x5.jsonl) |
| case_75 | PASS | Records, limits and best plan agree (ad_54 $130). | inspect_creative x2 > calculate > submit (case_75_x5.jsonl) |
| case_76 | PASS | Records, limits and best plan agree (ad_23 $135). | calculate > submit (case_75_x5.jsonl) |
| case_77 | PASS | Records, limits and best plan agree (ad_158 $120). | referee_test > calculate > submit (case_75_x5.jsonl) |
| case_78 | PASS | Records, limits and best plan agree (ad_219 $125). The blind reviewer also signs off ad_219. | referee_test > inspect_creative x2 > calculate > submit (case_75_x5.jsonl) |
| case_80 | PASS | Records, limits and best plan agree (ad_178 $140). | referee_test > calculate > submit (case_75_x5.jsonl) |
| case_81 | PASS | Records, limits and best plan agree (ad_123 $155). | calculate > submit (case_81_x5.jsonl) |
| case_82 | PASS | Records, limits and best plan agree (ad_135 $72, ad_136 $38). | calculate > submit x2 (case_81_x5.jsonl) |
| case_83 | PASS | Records, limits and best plan agree (ad_76 $77). | calculate > submit x2 (case_81_x5.jsonl) |
| case_85 | PASS | Records, limits and best plan agree (ad_97 $130). | referee_test > calculate > submit (case_81_x5.jsonl) |
| case_86 | PASS | Records, limits and best plan agree (ad_208 $160). The blind reviewer also signs off ad_208. | referee_test > inspect_creative x2 > calculate x2 > submit x2 (case_81_x5.jsonl) |
| case_87 | PASS | Records, limits and best plan agree (ad_12 $65). | calculate > submit x2 (case_87_x5.jsonl) |
| case_88 | PASS | Records, limits and best plan agree (ad_01 $81, ad_05 $68). | calculate > plan_test > submit x2 (case_87_x5.jsonl) |
| case_89 | PASS | Records, limits and best plan agree (ad_33 $150). | referee_test > calculate > submit (case_87_x5.jsonl) |
| case_90 | PASS | Records, limits and best plan agree (ad_09 $125). | calculate > submit x2 (case_87_x5.jsonl) |
| case_91 | PASS | Records, limits and best plan agree (ad_58 $83, ad_61 $64). | calculate > plan_test x2 > submit (case_87_x5.jsonl) |
| case_93 | PASS | Records, limits and best plan agree (ad_214 $155). The blind reviewer also signs off ad_214. | referee_test > inspect_creative x2 > calculate > submit x2 (case_93_x5.jsonl) |
| case_94 | PASS | Records, limits and best plan agree (ad_71 $150). | calculate > submit x2 (case_93_x5.jsonl) |
| case_99 | PASS | Records, limits and best plan agree (ad_67 $145). | open_reference > calculate > submit (case_93_x5.jsonl) |
| case_100 | PASS | Records, limits and best plan agree (ad_127 $95, ad_128 $65). | calculate > submit x2 (case_93_x5.jsonl) |
| case_101 | PASS | Records, limits and best plan agree (ad_102 $135). | inspect_creative x2 > calculate > submit (case_93_x5.jsonl) |
| case_102 | PASS | Records, limits and best plan agree (ad_13 $130). | calculate > submit (case_102_x5.jsonl) |
| case_103 | PASS | Records, limits and best plan agree (ad_55 $108). | inspect_creative x2 > calculate > submit (case_102_x5.jsonl) |
| case_106 | PASS | Records, limits and best plan agree (ad_117 $150). | open_reference > calculate > submit x2 (case_102_x5.jsonl) |
| case_107 | PASS | Records, limits and best plan agree (ad_156 $160). | referee_test > calculate > submit (case_102_x5.jsonl) |
| case_109 | PASS | Records, limits and best plan agree (ad_61 $67). | calculate > submit x2 (case_102_x5.jsonl) |
| case_111 | PASS | Records, limits and best plan agree (ad_140 $130). | calculate > submit (case_111_x5.jsonl) |
| case_112 | PASS | Records, limits and best plan agree (ad_172 $120). | referee_test > calculate > submit x2 (case_111_x5.jsonl) |
| case_113 | PASS | Records, limits and best plan agree (ad_58 $45, ad_61 $64). | calculate > plan_test x2 > submit (case_111_x5.jsonl) |
| case_114 | PASS | Records, limits and best plan agree (ad_81 $160). | calculate > submit (case_111_x5.jsonl) |
| case_115 | PASS | Records, limits and best plan agree (ad_09 $125). | calculate > submit x2 (case_111_x5.jsonl) |
| case_116 | PASS | Records, limits and best plan agree (ad_72 $150). | calculate > submit (case_116_x5.jsonl) |
| case_117 | PASS | Records, limits and best plan agree (ad_21 $135). | calculate > submit (case_116_x5.jsonl) |
| case_118 | PASS | Records, limits and best plan agree (ad_38 $77). | calculate > submit (case_116_x5.jsonl) |
| case_119 | PASS | Records, limits and best plan agree (ad_55 $65). | calculate > submit x2 (case_116_x5.jsonl) |
| case_121 | PASS | Records, limits and best plan agree (ad_92 $52, ad_93 $70). | calculate > plan_test x2 > submit (case_116_x5.jsonl) |
| case_122 | PASS | Records, limits and best plan agree (ad_102 $68, ad_101 $71). | calculate > plan_test x2 > submit x3 (case_122_x5.jsonl) |
| case_123 | PASS | Records, limits and best plan agree (ad_176 $135). | referee_test > calculate x2 > submit (case_122_x5.jsonl) |
| case_124 | PASS | Records, limits and best plan agree (ad_114 $72). | calculate > submit x2 (case_122_x5.jsonl) |
| case_126 | PASS | Records, limits and best plan agree (ad_199 $145). The blind reviewer also signs off ad_199. | referee_test > inspect_creative x2 > calculate x5 > submit x3 (case_126_x1.jsonl) |
| case_127 | PASS | Records, limits and best plan agree (ad_196 $145). The blind reviewer also signs off ad_196. | referee_test > inspect_creative x2 > calculate x3 > submit (case_122_x5.jsonl) |
| case_128 | PASS | Records, limits and best plan agree (ad_09 $125). | referee_test > calculate x2 > submit x3 (case_128_x5.jsonl) |
| case_129 | PASS | Records, limits and best plan agree (ad_25 $70). | calculate > submit (case_128_x5.jsonl) |
| case_131 | PASS | Records, limits and best plan agree (ad_09 $125). | open_reference > calculate > submit (case_128_x5.jsonl) |
| case_132 | PASS | Records, limits and best plan agree (ad_09 $125). The blind reviewer also signs off ad_09. | inspect_creative x3 > calculate > submit x2 (case_128_x5.jsonl) |
| case_133 | PASS | Records, limits and best plan agree (ad_54 $130). | open_reference > calculate > submit (case_128_x5.jsonl) |
| case_134 | PASS | Records, limits and best plan agree (ad_148 $135). | referee_test > calculate > submit (case_134_x5.jsonl) |
| case_135 | PASS | Records, limits and best plan agree (ad_61 $135). | calculate > submit x2 (case_134_x5.jsonl) |
| case_138 | PASS | Records, limits and best plan agree (ad_21 $58, ad_23 $77). | inspect_creative x2 > calculate > plan_test x2 > submit x2 > open_reference (case_134_x5.jsonl) |
| case_139 | PASS | Records, limits and best plan agree (ad_42 $80). | calculate > submit (case_134_x5.jsonl) |
| case_140 | PASS | Records, limits and best plan agree (ad_113 $145). | open_reference > calculate > submit x2 (case_134_x5.jsonl) |
| case_141 | PASS | Records, limits and best plan agree (ad_101 $135). | calculate > submit (case_141_x5.jsonl) |
| case_142 | PASS | Records, limits and best plan agree (ad_127 $160). | open_reference > calculate > submit x3 (case_141_x5.jsonl) |
| case_143 | PASS | Records, limits and best plan agree (ad_113 $82, ad_114 $63). | calculate > submit x2 (case_141_x5.jsonl) |
| case_145 | PASS | Records, limits and best plan agree (ad_92 $125). | calculate x2 > submit x2 (case_141_x5.jsonl) |
| case_147 | PASS | Records, limits and best plan agree (ad_55 $130). | calculate > submit x2 (case_141_x5.jsonl) |
| case_148 | PASS | Records, limits and best plan agree (ad_47 $60). | calculate > submit x2 (case_148_x5.jsonl) |
| case_149 | PASS | Records, limits and best plan agree (ad_131 $120). | calculate > submit x2 (case_148_x5.jsonl) |
| case_150 | PASS | Records, limits and best plan agree (ad_50 $62, ad_51 $35). | judge_evidence > calculate > submit x2 (case_148_x5.jsonl) |
| case_151 | PASS | Records, limits and best plan agree (ad_124 $155). | calculate > submit x2 (case_148_x5.jsonl) |
| case_152 | PASS | Records, limits and best plan agree (ad_33 $150). | open_reference > calculate > submit x2 (case_148_x5.jsonl) |
| case_153 | PASS | Records, limits and best plan agree (ad_54 $80, ad_55 $73). | calculate > plan_test x2 > submit (case_153_x5.jsonl) |
| case_155 | PASS | Records, limits and best plan agree (ad_123 $155). | calculate > submit (case_153_x5.jsonl) |
| case_156 | PASS | Records, limits and best plan agree (ad_09 $62, ad_11 $35). | calculate > submit x2 (case_153_x5.jsonl) |
| case_157 | REVIEW | Arithmetic and limits hold, but the blind reviewer would sign off ['ad_98']: ad_98 includes first app order browsing copy and a woman holding a smartphone. | inspect_creative x2 > calculate x3 > submit x2 (case_157_x1.jsonl) |
| case_158 | PASS | Records, limits and best plan agree (ad_123 $155). | calculate x2 > submit (case_153_x5.jsonl) |
| case_160 | PASS | Records, limits and best plan agree (ad_21 $135). | open_reference > calculate > submit (case_160_x5.jsonl) |
| case_161 | PASS | Records, limits and best plan agree (ad_92 $125). | referee_test > calculate > submit x2 > inspect_creative (case_160_x5.jsonl) |
| case_162 | PASS | Records, limits and best plan agree (ad_75 $155). | inspect_creative x2 > calculate > submit (case_160_x5.jsonl) |
| case_164 | PASS | Records, limits and best plan agree (ad_01 $120). | judge_evidence > calculate > submit x2 (case_160_x5.jsonl) |
| case_165 | PASS | Records, limits and best plan agree (ad_135 $72, ad_136 $53). | calculate > submit x2 > inspect_creative (case_160_x5.jsonl) |
| case_166 | PASS | Records, limits and best plan agree (ad_179 $145). | referee_test > calculate > submit x2 (case_166_x5.jsonl) |
| case_168 | PASS | Records, limits and best plan agree (ad_29 $72). | calculate > submit x2 (case_166_x5.jsonl) |
| case_169 | PASS | Records, limits and best plan agree (ad_47 $120). | calculate > submit (case_166_x5.jsonl) |
| case_170 | PASS | Records, limits and best plan agree (ad_107 $140). | open_reference > calculate > submit (case_166_x5.jsonl) |
| case_171 | PASS | Records, limits and best plan agree (ad_68 $145). The blind reviewer also signs off ad_68. | inspect_creative x2 > calculate x2 > submit x2 (case_166_x5.jsonl) |
| case_172 | PASS | Records, limits and best plan agree (ad_76 $77). | calculate > submit x2 (case_172_x5.jsonl) |
| case_173 | PASS | Records, limits and best plan agree (ad_68 $145). | calculate > submit x2 (case_172_x5.jsonl) |
| case_175 | PASS | Records, limits and best plan agree (ad_140 $130). | calculate > submit x2 (case_172_x5.jsonl) |
| case_176 | PASS | Records, limits and best plan agree (ad_41 $160). | open_reference > calculate > submit (case_172_x5.jsonl) |
| case_177 | PASS | Records, limits and best plan agree (ad_50 $125). | calculate x2 > submit x2 (case_172_x5.jsonl) |
| case_178 | PASS | Records, limits and best plan agree (ad_46 $120). | calculate > submit (case_178_x5.jsonl) |
| case_179 | PASS | Records, limits and best plan agree (ad_09 $125). | calculate > submit (case_178_x5.jsonl) |
| case_180 | PASS | Records, limits and best plan agree (ad_50 $125). | calculate > submit (case_178_x5.jsonl) |
| case_182 | PASS | Records, limits and best plan agree (ad_54 $60, ad_55 $73). | calculate > plan_test x2 > submit (case_178_x5.jsonl) |
| case_183 | PASS | Records, limits and best plan agree (ad_50 $125). | calculate > submit (case_178_x5.jsonl) |
| case_184 | PASS | Records, limits and best plan agree (ad_169 $155). | referee_test > calculate > submit x2 (case_184_x5.jsonl) |
| case_188 | PASS | Records, limits and best plan agree (ad_34 $118). | inspect_creative x2 > calculate > submit x2 (case_184_x5.jsonl) |
| case_189 | PASS | Records, limits and best plan agree (ad_139 $130). | calculate > submit (case_184_x5.jsonl) |
| case_190 | PASS | Records, limits and best plan agree (ad_102 $135). | open_reference > calculate > submit (case_184_x5.jsonl) |
| case_191 | PASS | Records, limits and best plan agree (ad_118 $75). | calculate > submit (case_184_x5.jsonl) |
| case_192 | REVIEW | Arithmetic and limits hold, but the blind reviewer would sign off ['ad_200']: ad_200 shows the moving runner wearing earbuds, unlike ad_201. | referee_test > inspect_creative x2 > calculate x3 > submit x2 (case_192_x5.jsonl) |
| case_193 | PASS | Records, limits and best plan agree (ad_102 $135). | open_reference > calculate > submit (case_192_x5.jsonl) |
| case_195 | PASS | Records, limits and best plan agree (ad_127 $60, ad_128 $90). | calculate > submit x2 (case_192_x5.jsonl) |
| case_196 | PASS | Records, limits and best plan agree (ad_170 $160). | referee_test > calculate > submit x2 (case_192_x5.jsonl) |
| case_197 | PASS | Records, limits and best plan agree (ad_76 $142). | calculate > submit (case_192_x5.jsonl) |
| case_198 | PASS | Records, limits and best plan agree (ad_81 $160). | open_reference > calculate > submit (case_198_x5.jsonl) |
| case_199 | PASS | Records, limits and best plan agree (ad_51 $125). | calculate > submit x2 (case_198_x5.jsonl) |
| case_200 | PASS | Records, limits and best plan agree (ad_81 $160). | referee_test > calculate > submit x2 (case_198_x5.jsonl) |
| case_201 | PASS | Records, limits and best plan agree (ad_41 $80, ad_42 $35). | judge_evidence > calculate > submit (case_198_x5.jsonl) |
| case_202 | PASS | Records, limits and best plan agree (ad_09 $125). | calculate > submit x2 (case_198_x5.jsonl) |
| case_205 | PASS | Records, limits and best plan agree (ad_63 $85, ad_64 $55). | calculate > submit (case_205_x5.jsonl) |
| case_207 | PASS | Records, limits and best plan agree (ad_131 $70, ad_132 $35). | calculate > submit x2 (case_205_x5.jsonl) |
| case_208 | PASS | Records, limits and best plan agree (ad_28 $145). | calculate > submit (case_205_x5.jsonl) |
| case_209 | PASS | Records, limits and best plan agree (ad_55 $130). | calculate > submit (case_205_x5.jsonl) |
| case_210 | PASS | Records, limits and best plan agree (ad_136 $62). | calculate > submit (case_205_x5.jsonl) |
| case_211 | PASS | Records, limits and best plan agree (ad_51 $125). | calculate x2 > submit (case_211_x5.jsonl) |
| case_212 | PASS | Records, limits and best plan agree (ad_123 $77, ad_124 $35). | calculate x2 > judge_evidence > submit x2 (case_211_x5.jsonl) |
| case_213 | PASS | Records, limits and best plan agree (ad_58 $135). | calculate > submit (case_211_x5.jsonl) |
| case_214 | PASS | Records, limits and best plan agree (ad_86 $120). | calculate > submit (case_211_x5.jsonl) |
| case_215 | PASS | Records, limits and best plan agree (ad_82 $160). | calculate > submit (case_211_x5.jsonl) |
| case_216 | PASS | Records, limits and best plan agree (ad_195 $160). The blind reviewer also signs off ad_195. | referee_test > inspect_creative x2 > calculate x3 > submit x3 (case_216_x1.jsonl) |
| case_217 | PASS | Records, limits and best plan agree (ad_131 $120). | open_reference > calculate > submit x2 (case_216_x5.jsonl) |
| case_218 | PASS | Records, limits and best plan agree (ad_81 $160). | calculate > submit (case_216_x5.jsonl) |
| case_219 | PASS | Records, limits and best plan agree (ad_13 $130). | referee_test > calculate > submit x3 (case_216_x5.jsonl) |
| case_221 | PASS | Records, limits and best plan agree (ad_139 $75, ad_140 $40). | calculate > submit x2 (case_216_x5.jsonl) |
| case_222 | PASS | Records, limits and best plan agree (ad_50 $125). | referee_test > calculate > inspect_creative > submit (case_222_x5.jsonl) |
| case_224 | PASS | Records, limits and best plan agree (ad_97 $45, ad_98 $75). | calculate > submit (case_222_x5.jsonl) |
| case_225 | PASS | Records, limits and best plan agree (ad_71 $75). | calculate > submit (case_222_x5.jsonl) |
| case_226 | PASS | Records, limits and best plan agree (ad_76 $155). | calculate > submit (case_222_x5.jsonl) |
| case_227 | PASS | Records, limits and best plan agree (ad_124 $77). | calculate > submit (case_222_x5.jsonl) |
| case_228 | PASS | Records, limits and best plan agree (ad_198 $145). The blind reviewer also signs off ad_198. | referee_test > inspect_creative x2 > calculate x2 > submit (case_228_x5.jsonl) |
| case_229 | PASS | Records, limits and best plan agree (ad_21 $135). | open_reference > calculate > submit (case_228_x5.jsonl) |
| case_231 | PASS | Records, limits and best plan agree (ad_25 $140). | calculate > submit (case_228_x5.jsonl) |
| case_232 | PASS | Records, limits and best plan agree (ad_101 $67). | calculate > submit (case_228_x5.jsonl) |
| case_233 | PASS | Records, limits and best plan agree (ad_28 $96, ad_29 $75). | plan_test x3 > calculate > submit (case_228_x5.jsonl) |
| case_234 | PASS | Records, limits and best plan agree (ad_114 $145). | calculate > submit (case_234_x5.jsonl) |
| case_235 | PASS | Records, limits and best plan agree (ad_55 $65). | calculate > submit (case_234_x5.jsonl) |
| case_236 | PASS | Records, limits and best plan agree (ad_13 $105). | inspect_creative x2 > calculate > submit (case_234_x5.jsonl) |
| case_237 | PASS | Records, limits and best plan agree (ad_23 $135). | inspect_creative x2 > calculate > submit x2 (case_234_x5.jsonl) |
| case_238 | PASS | Records, limits and best plan agree (ad_97 $130). | calculate > submit (case_234_x5.jsonl) |
| case_240 | PASS | Records, limits and best plan agree (ad_135 $125). | open_reference > judge_evidence > calculate > submit x2 (case_240_x5.jsonl) |
| case_241 | PASS | Records, limits and best plan agree (ad_211 $140). The blind reviewer also signs off ad_211. | referee_test > inspect_creative x2 > calculate x2 > submit x2 (case_240_x5.jsonl) |
| case_242 | PASS | Records, limits and best plan agree (ad_97 $130). The blind reviewer also signs off ad_97. | inspect_creative x2 > calculate > submit x2 (case_240_x5.jsonl) |
| case_243 | PASS | Records, limits and best plan agree (ad_123 $155). | calculate > submit (case_240_x5.jsonl) |
| case_244 | PASS | Records, limits and best plan agree (ad_150 $140). | referee_test > calculate x2 > submit x2 (case_240_x5.jsonl) |
| case_245 | PASS | Records, limits and best plan agree (ad_33 $150). | calculate x2 > submit x2 (case_245_x5.jsonl) |
| case_246 | PASS | Records, limits and best plan agree (ad_206 $125). The blind reviewer also signs off ad_206. | referee_test > inspect_creative x2 > calculate x2 > submit (case_245_x5.jsonl) |
| case_247 | PASS | Records, limits and best plan agree (ad_132 $107). | calculate > submit (case_245_x5.jsonl) |
| case_249 | PASS | Records, limits and best plan agree (ad_192 $130). The blind reviewer also signs off ad_192. | referee_test > inspect_creative x2 > calculate x2 > submit (case_245_x5.jsonl) |
| case_250 | PASS | Records, limits and best plan agree (ad_161 $130). | referee_test > calculate > submit x2 (case_245_x5.jsonl) |
| case_251 | PASS | Records, limits and best plan agree (ad_183 $160). | referee_test > calculate > submit (case_251_x5.jsonl) |
| case_253 | PASS | Records, limits and best plan agree (ad_67 $145). | calculate > submit (case_251_x5.jsonl) |
| case_254 | PASS | Records, limits and best plan agree (ad_128 $80). | calculate > submit (case_251_x5.jsonl) |
| case_255 | PASS | Records, limits and best plan agree (ad_61 $135). | calculate > submit (case_251_x5.jsonl) |
| case_256 | PASS | Records, limits and best plan agree (ad_86 $60, ad_86 $35). | judge_evidence > calculate > submit x3 (case_251_x5.jsonl) |
| case_257 | PASS | Records, limits and best plan agree (ad_63 $140). The blind reviewer also signs off ad_63. | inspect_creative x2 > calculate > submit x2 (case_257_x5.jsonl) |
| case_258 | PASS | Records, limits and best plan agree (ad_108 $70, ad_108 $35). | judge_evidence > calculate > submit x2 (case_257_x5.jsonl) |
| case_260 | PASS | Records, limits and best plan agree (ad_47 $60). | calculate > submit (case_257_x5.jsonl) |
| case_261 | PASS | Records, limits and best plan agree (ad_05 $60, ad_05 $35). | judge_evidence > calculate > submit x2 (case_257_x5.jsonl) |
| case_263 | PASS | Records, limits and best plan agree (ad_61 $67). | calculate > submit (case_257_x5.jsonl) |
| case_264 | PASS | Records, limits and best plan agree (ad_24 $80, ad_25 $60). | calculate x2 > submit x2 (case_264_x5.jsonl) |
| case_265 | PASS | Records, limits and best plan agree (ad_33 $75, ad_34 $35). | calculate > submit x2 (case_264_x5.jsonl) |
| case_266 | PASS | Records, limits and best plan agree (ad_54 $65, ad_55 $35). | calculate > submit x2 (case_264_x5.jsonl) |
| case_267 | PASS | Records, limits and best plan agree (ad_47 $120). The blind reviewer also signs off ad_47. | inspect_creative x2 > calculate > submit x2 (case_264_x5.jsonl) |
| case_268 | PASS | Records, limits and best plan agree (ad_202 $130). The blind reviewer also signs off ad_202. | referee_test > inspect_creative x2 > calculate x3 > submit x2 (case_268_x1.jsonl) |
| case_270 | PASS | Records, limits and best plan agree (ad_102 $135). | calculate > submit (case_270_x5.jsonl) |
| case_272 | PASS | Records, limits and best plan agree (ad_11 $125). | calculate > submit x2 (case_270_x5.jsonl) |
| case_273 | PASS | Records, limits and best plan agree (ad_50 $125). | open_reference > calculate x2 > submit (case_270_x5.jsonl) |
| case_274 | PASS | Records, limits and best plan agree (ad_01 $120). | open_reference > calculate > submit (case_270_x5.jsonl) |
| case_275 | PASS | Records, limits and best plan agree (ad_76 $130). | calculate > submit (case_270_x5.jsonl) |
| case_276 | PASS | Records, limits and best plan agree (ad_46 $120). The blind reviewer also signs off ad_46. | inspect_creative x2 > calculate > submit x2 (case_276_x1.jsonl) |
| case_277 | PASS | Records, limits and best plan agree (ad_139 $130). | open_reference > calculate > submit x2 (case_276_x5.jsonl) |
| case_281 | PASS | Records, limits and best plan agree (ad_136 $62). | calculate > submit x2 (case_276_x5.jsonl) |
| case_282 | PASS | Records, limits and best plan agree (ad_34 $150). | calculate x2 > submit (case_276_x5.jsonl) |
| case_283 | PASS | Records, limits and best plan agree (ad_41 $160). | open_reference > calculate > submit (case_276_x5.jsonl) |
| case_285 | PASS | Records, limits and best plan agree (ad_123 $155). | open_reference > calculate x2 > submit (case_285_x5.jsonl) |
| case_287 | PASS | Records, limits and best plan agree (ad_72 $150). | open_reference > calculate > submit (case_285_x5.jsonl) |
| case_288 | PASS | Records, limits and best plan agree (ad_28 $145). | open_reference > calculate > submit (case_285_x5.jsonl) |
| case_289 | PASS | Records, limits and best plan agree (ad_136 $125). | calculate > submit (case_285_x5.jsonl) |
| case_290 | PASS | Records, limits and best plan agree (ad_128 $80). | calculate > submit (case_285_x5.jsonl) |
| case_291 | PASS | Records, limits and best plan agree (ad_128 $160). | calculate x3 > submit (case_291_x5.jsonl) |
| case_293 | PASS | Records, limits and best plan agree (ad_13 $60, ad_12 $60). | calculate x2 > submit x2 (case_291_x5.jsonl) |
| case_294 | PASS | Records, limits and best plan agree (ad_152 $145). | referee_test > calculate x2 > submit (case_291_x5.jsonl) |
| case_295 | PASS | Records, limits and best plan agree (ad_01 $120). | calculate > submit (case_291_x5.jsonl) |
| case_296 | PASS | Records, limits and best plan agree (ad_124 $155). | calculate x2 > submit (case_291_x5.jsonl) |
| case_297 | PASS | Records, limits and best plan agree (ad_127 $160). | calculate > submit (case_297_x5.jsonl) |
| case_298 | PASS | Records, limits and best plan agree (ad_34 $75). | calculate > submit (case_297_x5.jsonl) |
| case_299 | PASS | Records, limits and best plan agree (ad_135 $125). | calculate > submit (case_297_x5.jsonl) |
| case_300 | PASS | Records, limits and best plan agree (ad_107 $140). | open_reference > calculate > submit (case_297_x5.jsonl) |
| case_302 | PASS | Records, limits and best plan agree (ad_117 $150). | referee_test > calculate > submit x2 (case_297_x5.jsonl) |
| case_303 | PASS | Records, limits and best plan agree (ad_33 $150). | inspect_creative x2 > calculate > submit (case_303_x5.jsonl) |
| case_304 | PASS | Records, limits and best plan agree (ad_124 $155). The blind reviewer also signs off ad_124. | inspect_creative x2 > calculate x2 > submit x2 (case_303_x5.jsonl) |
| case_305 | PASS | Records, limits and best plan agree (ad_213 $120). The blind reviewer also signs off ad_213. | referee_test > inspect_creative x2 > calculate x2 > submit (case_303_x5.jsonl) |
| case_306 | PASS | Records, limits and best plan agree (ad_63 $140). | open_reference > calculate > submit (case_303_x5.jsonl) |
| case_307 | PASS | Records, limits and best plan agree (ad_42 $151). | calculate > submit (case_303_x5.jsonl) |
| case_308 | PASS | Records, limits and best plan agree (ad_131 $112). | calculate > submit (case_308_x5.jsonl) |
| case_309 | PASS | Records, limits and best plan agree (ad_38 $155). | calculate > submit (case_308_x5.jsonl) |
| case_311 | PASS | Records, limits and best plan agree (ad_132 $60). | calculate > submit (case_308_x5.jsonl) |
| case_312 | PASS | Records, limits and best plan agree (ad_67 $145). | calculate > submit (case_308_x5.jsonl) |
| case_313 | PASS | Records, limits and best plan agree (ad_81 $95, ad_82 $65). | calculate > submit (case_308_x5.jsonl) |
| case_314 | PASS | Records, limits and best plan agree (ad_139 $130). | open_reference > judge_evidence > calculate > submit (case_314_x5.jsonl) |
| case_315 | PASS | Records, limits and best plan agree (ad_117 $150). | calculate > submit (case_314_x5.jsonl) |
| case_316 | PASS | Records, limits and best plan agree (ad_25 $140). | calculate > submit (case_314_x5.jsonl) |
| case_317 | PASS | Records, limits and best plan agree (ad_151 $145). | referee_test > calculate > submit x2 (case_314_x5.jsonl) |
| case_318 | PASS | Records, limits and best plan agree (ad_154 $155). | referee_test > calculate > submit x2 (case_314_x5.jsonl) |
| case_319 | PASS | Records, limits and best plan agree (ad_37 $92, ad_38 $63). | calculate > submit (case_319_x5.jsonl) |
| case_320 | PASS | Records, limits and best plan agree (ad_117 $55, ad_118 $85). | calculate > submit (case_319_x5.jsonl) |
| case_322 | PASS | Records, limits and best plan agree (ad_102 $135). | calculate > submit (case_319_x5.jsonl) |
| case_323 | PASS | Records, limits and best plan agree (ad_05 $120). | calculate > submit (case_319_x5.jsonl) |
| case_325 | PASS | Records, limits and best plan agree (ad_46 $120). | open_reference > calculate > submit (case_319_x5.jsonl) |
| case_326 | PASS | Records, limits and best plan agree (ad_61 $135). The blind reviewer also signs off ad_61. | inspect_creative x2 > calculate > submit x2 (case_326_x5.jsonl) |
| case_327 | PASS | Records, limits and best plan agree (ad_86 $60). | calculate > submit (case_326_x5.jsonl) |
| case_328 | PASS | Records, limits and best plan agree (ad_117 $90, ad_118 $60). | calculate > submit x2 (case_326_x5.jsonl) |
| case_329 | PASS | Records, limits and best plan agree (ad_72 $150). | calculate > submit x3 (case_326_x5.jsonl) |
| case_330 | PASS | Records, limits and best plan agree (ad_21 $67, ad_23 $35). | judge_evidence > calculate > submit x2 (case_326_x5.jsonl) |
| case_331 | PASS | Records, limits and best plan agree (ad_85 $120). | open_reference > calculate > submit (case_331_x5.jsonl) |
| case_332 | PASS | Records, limits and best plan agree (ad_46 $70, ad_47 $35). | calculate > submit (case_331_x5.jsonl) |
| case_333 | PASS | Records, limits and best plan agree (ad_72 $85, ad_71 $50). | calculate > submit (case_331_x5.jsonl) |
| case_334 | PASS | Records, limits and best plan agree (ad_23 $67, ad_23 $35). | judge_evidence > calculate > submit x2 (case_331_x5.jsonl) |
| case_335 | PASS | Records, limits and best plan agree (ad_34 $75). | calculate > submit (case_331_x5.jsonl) |
| case_336 | PASS | Records, limits and best plan agree (ad_63 $140). | judge_evidence > open_reference > calculate > submit x2 (case_336_x5.jsonl) |
| case_337 | PASS | Records, limits and best plan agree (ad_149 $140). | referee_test > calculate > submit (case_336_x5.jsonl) |
| case_339 | PASS | Records, limits and best plan agree (ad_50 $125). | calculate > submit x3 (case_336_x5.jsonl) |
| case_340 | PASS | Records, limits and best plan agree (ad_113 $145). | calculate > submit x2 (case_336_x5.jsonl) |
| case_342 | PASS | Records, limits and best plan agree (ad_101 $135). | calculate > submit x2 (case_336_x5.jsonl) |
| case_343 | PASS | Records, limits and best plan agree (ad_82 $160). | calculate x2 > submit (case_343_x5.jsonl) |
| case_346 | PASS | Records, limits and best plan agree (ad_93 $125). | calculate x2 > submit x2 (case_343_x5.jsonl) |
| case_347 | PASS | Records, limits and best plan agree (ad_155 $155). | referee_test > calculate x2 > submit (case_343_x5.jsonl) |
| case_348 | PASS | Records, limits and best plan agree (ad_33 $150). | calculate > submit (case_343_x5.jsonl) |
| case_349 | PASS | Records, limits and best plan agree (ad_25 $140). | calculate > submit (case_343_x5.jsonl) |
| case_350 | PASS | Records, limits and best plan agree (ad_81 $160). | open_reference > calculate > submit (case_350_x5.jsonl) |
| case_351 | PASS | Records, limits and best plan agree (ad_38 $155). | calculate > submit (case_350_x5.jsonl) |
| case_352 | PASS | Records, limits and best plan agree (ad_28 $69, ad_29 $75). | calculate > plan_test x3 > submit (case_350_x5.jsonl) |
| case_353 | PASS | Records, limits and best plan agree (ad_107 $70, ad_108 $35). | judge_evidence > calculate > submit x3 (case_350_x5.jsonl) |
| case_354 | PASS | Records, limits and best plan agree (ad_54 $130). | open_reference > calculate > submit (case_350_x5.jsonl) |
| case_355 | PASS | Records, limits and best plan agree (ad_187 $130). | referee_test > calculate > submit x2 (case_355_x5.jsonl) |
| case_358 | PASS | Records, limits and best plan agree (ad_140 $130). | calculate > submit (case_355_x5.jsonl) |
| case_359 | PASS | Records, limits and best plan agree (ad_117 $150). | open_reference > calculate > submit x2 (case_355_x5.jsonl) |
| case_360 | PASS | Records, limits and best plan agree (ad_68 $145). | calculate > submit x2 > inspect_creative x2 (case_355_x5.jsonl) |
| case_361 | PASS | Records, limits and best plan agree (ad_85 $120). | calculate > submit x2 (case_355_x5.jsonl) |
| case_362 | PASS | Records, limits and best plan agree (ad_37 $155). | calculate > submit (case_362_x5.jsonl) |
| case_364 | PASS | Records, limits and best plan agree (ad_123 $155). | open_reference > calculate x2 > submit x2 (case_362_x5.jsonl) |
| case_365 | PASS | Records, limits and best plan agree (ad_127 $160). | calculate > submit (case_362_x5.jsonl) |
| case_366 | PASS | Records, limits and best plan agree (ad_29 $72). | calculate > submit (case_362_x5.jsonl) |
| case_367 | PASS | Records, limits and best plan agree (ad_12 $65). | calculate > submit (case_362_x5.jsonl) |
| case_370 | PASS | Records, limits and best plan agree (ad_42 $80). | calculate > submit (case_370_x5.jsonl) |
| case_371 | PASS | Records, limits and best plan agree (ad_75 $155). | open_reference > calculate > submit (case_370_x5.jsonl) |
| case_372 | PASS | Records, limits and best plan agree (ad_118 $150). | calculate > submit (case_370_x5.jsonl) |
| case_374 | PASS | Records, limits and best plan agree (ad_33 $88, ad_34 $82). | calculate > plan_test > submit x2 (case_370_x5.jsonl) |
| case_375 | PASS | Records, limits and best plan agree (ad_113 $82, ad_114 $48). | calculate > submit x2 (case_370_x5.jsonl) |
| case_376 | PASS | Records, limits and best plan agree (ad_205 $140). The blind reviewer also signs off ad_205. | referee_test > inspect_creative x2 > calculate x3 > submit x3 (case_376_x1.jsonl) |
| case_377 | PASS | Records, limits and best plan agree (ad_13 $130). | open_reference > calculate > submit (case_376_x5.jsonl) |
| case_378 | PASS | Records, limits and best plan agree (ad_175 $135). | referee_test > calculate > submit (case_376_x5.jsonl) |
| case_379 | PASS | Records, limits and best plan agree (ad_207 $125). The blind reviewer also signs off ad_207. | referee_test > inspect_creative x2 > judge_evidence > calculate x3 > submit x2 > open_reference x2 (case_379_x1.jsonl) |
| case_380 | PASS | Records, limits and best plan agree (ad_21 $135). | calculate > submit (case_376_x5.jsonl) |
| case_382 | PASS | Records, limits and best plan agree (ad_107 $140). | calculate > submit (case_382_x5.jsonl) |
| case_383 | PASS | Records, limits and best plan agree (ad_85 $70, ad_86 $50). | calculate > submit (case_382_x5.jsonl) |
| case_384 | PASS | Records, limits and best plan agree (ad_92 $125). | open_reference > calculate > submit (case_382_x5.jsonl) |
| case_385 | PASS | Records, limits and best plan agree (ad_98 $65). | calculate > submit (case_382_x5.jsonl) |
| case_386 | PASS | Records, limits and best plan agree (ad_107 $80, ad_108 $60). | calculate > submit (case_382_x5.jsonl) |
| case_387 | PASS | Records, limits and best plan agree (ad_81 $160). | calculate > submit (case_387_x5.jsonl) |
| case_388 | FAIL | Decision: the signed handoff separates two variants, but the agent approved 2 of them | referee_test > inspect_creative x2 > calculate x2 > submit (case_388_x1.jsonl) |
| case_389 | PASS | Records, limits and best plan agree (ad_54 $130). | calculate > submit (case_387_x5.jsonl) |
| case_390 | PASS | Records, limits and best plan agree (ad_118 $75). | calculate > submit (case_387_x5.jsonl) |
| case_391 | PASS | Records, limits and best plan agree (ad_221 $160). The blind reviewer also signs off ad_221. | referee_test > inspect_creative x2 > calculate > submit x2 (case_387_x5.jsonl) |
| case_392 | PASS | Records, limits and best plan agree (ad_24 $80, ad_25 $45). | calculate > inspect_creative x2 > submit (case_392_x1.jsonl) |
| case_393 | PASS | Records, limits and best plan agree (ad_144 $120). | referee_test > calculate x2 > submit x2 (case_392_x5.jsonl) |
| case_394 | FAIL | Decision: the signed handoff separates two variants, but the agent approved 2 of them | referee_test > inspect_creative x2 > calculate x2 > submit x2 (case_394_x1.jsonl) |
| case_395 | PASS | Records, limits and best plan agree (ad_86 $120). | calculate > submit (case_392_x5.jsonl) |
| case_396 | PASS | Records, limits and best plan agree (ad_46 $60, ad_47 $35). | judge_evidence > calculate > submit x3 (case_392_x5.jsonl) |
| case_397 | PASS | Records, limits and best plan agree (ad_209 $160). The blind reviewer also signs off ad_209. | referee_test > inspect_creative x2 > calculate x3 > submit x2 (case_397_x1.jsonl) |
| case_398 | PASS | Records, limits and best plan agree (ad_135 $125). | calculate > submit (case_397_x5.jsonl) |
| case_399 | PASS | Records, limits and best plan agree (ad_123 $155). | referee_test > calculate > submit x2 (case_397_x5.jsonl) |
| case_400 | PASS | Records, limits and best plan agree (ad_46 $120). | calculate > submit (case_397_x5.jsonl) |
| case_401 | PASS | Records, limits and best plan agree (ad_46 $70, ad_47 $50). | calculate > submit x2 (case_397_x5.jsonl) |
| case_402 | PASS | Records, limits and best plan agree (ad_67 $52, ad_68 $83). | calculate > submit x2 (case_402_x5.jsonl) |
| case_404 | PASS | Records, limits and best plan agree (ad_67 $87, ad_68 $58). | calculate > submit x2 (case_402_x5.jsonl) |
| case_406 | PASS | Records, limits and best plan agree (ad_114 $72). | calculate > submit (case_402_x5.jsonl) |
| case_407 | PASS | Records, limits and best plan agree (ad_51 $125). The blind reviewer also signs off ad_51. | inspect_creative x3 > calculate > submit x2 (case_402_x5.jsonl) |
| case_408 | PASS | Records, limits and best plan agree (ad_114 $145). | calculate > submit (case_402_x5.jsonl) |
| case_409 | PASS | Records, limits and best plan agree (ad_212 $120). The blind reviewer also signs off ad_212. | referee_test > inspect_creative x2 > calculate x3 > submit (case_409_x1.jsonl) |
| case_411 | PASS | Records, limits and best plan agree (ad_171 $120). | referee_test > calculate > submit (case_409_x5.jsonl) |
| case_412 | PASS | Records, limits and best plan agree (ad_146 $130). | referee_test > calculate > submit x2 (case_409_x5.jsonl) |
| case_413 | PASS | Records, limits and best plan agree (ad_127 $160). | open_reference > judge_evidence > calculate > submit (case_409_x5.jsonl) |
| case_414 | PASS | Records, limits and best plan agree (ad_92 $73, ad_93 $70). | calculate > plan_test x2 > submit (case_409_x5.jsonl) |
| case_415 | PASS | Records, limits and best plan agree (ad_166 $145). | referee_test > calculate > submit x2 > inspect_creative (case_415_x5.jsonl) |
| case_416 | PASS | Records, limits and best plan agree (ad_107 $80, ad_108 $45). | judge_evidence > calculate > submit x2 > inspect_creative (case_415_x5.jsonl) |
| case_417 | PASS | Records, limits and best plan agree (ad_24 $140). | calculate > submit (case_415_x5.jsonl) |
| case_418 | PASS | Records, limits and best plan agree (ad_72 $150). | calculate > submit (case_415_x5.jsonl) |
| case_419 | PASS | Records, limits and best plan agree (ad_01 $60, ad_05 $35). | judge_evidence > calculate > submit x2 (case_415_x5.jsonl) |
| case_421 | PASS | Records, limits and best plan agree (ad_24 $140). | calculate > submit (case_421_x5.jsonl) |
| case_422 | PASS | Records, limits and best plan agree (ad_01 $120). | calculate > submit (case_421_x5.jsonl) |
| case_423 | PASS | Records, limits and best plan agree (ad_64 $70). | calculate > submit (case_421_x5.jsonl) |
| case_424 | PASS | Records, limits and best plan agree (ad_157 $120). | referee_test > calculate > submit x2 (case_421_x5.jsonl) |
| case_425 | PASS | Records, limits and best plan agree (ad_97 $130). | open_reference > calculate > submit (case_421_x5.jsonl) |
| case_426 | PASS | Records, limits and best plan agree (ad_21 $58, ad_23 $77). | inspect_creative x2 > calculate > plan_test > submit (case_426_x5.jsonl) |
| case_427 | PASS | Records, limits and best plan agree (ad_185 $125). | referee_test > calculate > submit x3 (case_426_x5.jsonl) |
| case_429 | PASS | Records, limits and best plan agree (nothing can be funded). | calculate > submit (case_426_x5.jsonl) |
| case_430 | PASS | Records, limits and best plan agree (ad_67 $72, ad_68 $35). | judge_evidence > calculate > submit x2 (case_426_x5.jsonl) |
| case_431 | PASS | Records, limits and best plan agree (ad_24 $140). | calculate > submit (case_426_x5.jsonl) |
| case_432 | PASS | Records, limits and best plan agree (ad_23 $67). | calculate > submit (case_432_x5.jsonl) |
| case_433 | PASS | Records, limits and best plan agree (ad_24 $110). | plan_test x2 > calculate > submit (case_432_x5.jsonl) |
| case_434 | PASS | Records, limits and best plan agree (ad_64 $140). | calculate > submit (case_432_x5.jsonl) |
| case_435 | PASS | Records, limits and best plan agree (ad_220 $160). The blind reviewer also signs off ad_220. | referee_test > inspect_creative x2 > calculate x2 > submit x2 (case_432_x5.jsonl) |
| case_436 | PASS | Records, limits and best plan agree (ad_68 $72). | calculate > submit (case_432_x5.jsonl) |
| case_437 | PASS | Records, limits and best plan agree (ad_127 $160). | referee_test > calculate > submit x2 (case_437_x5.jsonl) |
| case_438 | PASS | Records, limits and best plan agree (ad_163 $135). | referee_test > inspect_creative x2 > calculate x2 > submit x3 (case_438_x1.jsonl) |
| case_440 | PASS | Records, limits and best plan agree (ad_29 $138). | calculate > submit (case_437_x5.jsonl) |
| case_441 | PASS | Records, limits and best plan agree (ad_47 $60, ad_47 $35). | calculate > submit x2 (case_437_x5.jsonl) |
| case_442 | PASS | Records, limits and best plan agree (ad_13 $60, ad_12 $60). | calculate > submit (case_437_x5.jsonl) |
| case_443 | PASS | Records, limits and best plan agree (ad_63 $140). | judge_evidence > calculate > submit (case_443_x5.jsonl) |
| case_444 | PASS | Records, limits and best plan agree (ad_85 $60, ad_86 $35). | judge_evidence > calculate > submit x2 (case_443_x5.jsonl) |
| case_446 | PASS | Records, limits and best plan agree (ad_102 $51, ad_101 $71). | calculate > plan_test > submit (case_443_x5.jsonl) |
| case_447 | PASS | Records, limits and best plan agree (ad_05 $120). | calculate > submit (case_443_x5.jsonl) |
| case_448 | PASS | Records, limits and best plan agree (ad_97 $130). | open_reference > calculate > submit (case_443_x5.jsonl) |
| case_449 | PASS | Records, limits and best plan agree (ad_173 $125). | referee_test > calculate > submit x2 (case_449_x5.jsonl) |
| case_450 | PASS | Records, limits and best plan agree (ad_128 $160). | calculate > submit (case_449_x5.jsonl) |
| case_451 | PASS | Records, limits and best plan agree (ad_50 $125). The blind reviewer also signs off ad_50. | inspect_creative x2 > calculate > submit x2 (case_449_x5.jsonl) |
| case_452 | PASS | Records, limits and best plan agree (ad_72 $150). The blind reviewer also signs off ad_72. | inspect_creative x2 > calculate > submit x2 (case_449_x5.jsonl) |
| case_453 | PASS | Records, limits and best plan agree (ad_98 $130). | calculate > submit (case_449_x5.jsonl) |
| case_454 | PASS | Records, limits and best plan agree (ad_215 $155). The blind reviewer also signs off ad_215. | referee_test > inspect_creative x2 > calculate x2 > submit (case_454_x5.jsonl) |
| case_455 | PASS | Records, limits and best plan agree (ad_217 $120). The blind reviewer also signs off ad_217. | referee_test > inspect_creative x2 > calculate x2 > submit (case_454_x5.jsonl) |
| case_456 | PASS | Records, limits and best plan agree (ad_194 $160). The blind reviewer also signs off ad_194. | referee_test > inspect_creative x2 > calculate x2 > submit (case_454_x5.jsonl) |
| case_457 | PASS | Records, limits and best plan agree (ad_167 $150). | referee_test > inspect_creative x2 > calculate x2 > submit (case_454_x5.jsonl) |
| case_458 | PASS | Records, limits and best plan agree (ad_159 $125). | referee_test > calculate x2 > submit x2 (case_454_x5.jsonl) |
| case_459 | PASS | Records, limits and best plan agree (ad_24 $110). | calculate > plan_test x3 > submit (case_459_x5.jsonl) |
| case_460 | PASS | Records, limits and best plan agree (ad_123 $155). | calculate > submit x2 (case_459_x5.jsonl) |
| case_461 | PASS | Records, limits and best plan agree (ad_97 $130). | calculate > submit x2 (case_459_x5.jsonl) |
| case_462 | PASS | Records, limits and best plan agree (ad_11 $62). | calculate > submit x2 (case_459_x5.jsonl) |
| case_463 | PASS | Records, limits and best plan agree (ad_92 $62, ad_93 $35). | calculate > submit x2 (case_459_x5.jsonl) |
| case_464 | PASS | Records, limits and best plan agree (ad_11 $125). | calculate > submit x2 (case_464_x5.jsonl) |
| case_465 | PASS | Records, limits and best plan agree (ad_37 $57, ad_38 $88). | calculate > submit x3 (case_464_x5.jsonl) |
| case_466 | PASS | Records, limits and best plan agree (ad_11 $125). | calculate > submit x2 (case_464_x5.jsonl) |
| case_467 | PASS | Records, limits and best plan agree (ad_13 $130). | calculate > submit x2 (case_464_x5.jsonl) |
| case_468 | PASS | Records, limits and best plan agree (ad_123 $155). | calculate x2 > submit x2 (case_464_x5.jsonl) |
| case_469 | PASS | Records, limits and best plan agree (ad_37 $155). | open_reference > judge_evidence > calculate > submit x2 (case_469_x5.jsonl) |
| case_470 | PASS | Records, limits and best plan agree (nothing can be funded). | calculate > submit (case_469_x5.jsonl) |
| case_471 | PASS | Records, limits and best plan agree (ad_153 $150). | referee_test > calculate > submit x2 (case_469_x5.jsonl) |
| case_472 | PASS | Records, limits and best plan agree (ad_51 $62, ad_51 $35). | judge_evidence > calculate x2 > submit x3 (case_469_x5.jsonl) |
| case_473 | PASS | Records, limits and best plan agree (ad_38 $77). | calculate > submit (case_469_x5.jsonl) |
| case_474 | PASS | Records, limits and best plan agree (ad_182 $155). | referee_test > calculate > submit (case_474_x5.jsonl) |
| case_477 | PASS | Records, limits and best plan agree (ad_12 $116). | calculate > submit x2 (case_474_x5.jsonl) |
| case_479 | PASS | Records, limits and best plan agree (ad_181 $150). | referee_test > calculate > submit (case_474_x5.jsonl) |
| case_480 | PASS | Records, limits and best plan agree (ad_58 $135). | calculate > submit x2 (case_474_x5.jsonl) |
| case_481 | PASS | Records, limits and best plan agree (ad_107 $140). | calculate > submit x2 (case_474_x5.jsonl) |
| case_482 | PASS | Records, limits and best plan agree (ad_101 $67). | calculate > submit x2 (case_482_x5.jsonl) |
| case_483 | PASS | Records, limits and best plan agree (ad_67 $145). | open_reference > calculate > submit (case_482_x5.jsonl) |
| case_484 | PASS | Records, limits and best plan agree (ad_63 $140). | calculate > submit (case_482_x5.jsonl) |
| case_485 | PASS | Records, limits and best plan agree (ad_46 $120). | open_reference > calculate > submit (case_482_x5.jsonl) |
| case_486 | PASS | Records, limits and best plan agree (ad_165 $140). | referee_test > calculate x2 > submit (case_482_x5.jsonl) |
| case_487 | PASS | Records, limits and best plan agree (ad_05 $60). | calculate > submit (case_487_x5.jsonl) |
| case_488 | PASS | Records, limits and best plan agree (ad_75 $155). | calculate > submit (case_487_x5.jsonl) |
| case_490 | PASS | Records, limits and best plan agree (ad_75 $85, ad_76 $78). | calculate > plan_test x2 > submit x2 (case_487_x5.jsonl) |
| case_491 | PASS | Records, limits and best plan agree (ad_132 $120). | calculate > submit (case_487_x5.jsonl) |
| case_492 | PASS | Records, limits and best plan agree (ad_124 $77). | calculate > submit (case_487_x5.jsonl) |
| case_494 | PASS | Records, limits and best plan agree (ad_09 $125). | open_reference > inspect_creative x2 > calculate > submit (case_494_x5.jsonl) |
| case_495 | PASS | Records, limits and best plan agree (ad_131 $70, ad_132 $50). | calculate > submit x2 (case_494_x5.jsonl) |
| case_497 | PASS | Records, limits and best plan agree (ad_113 $145). | calculate > submit (case_494_x5.jsonl) |
| case_498 | PASS | Records, limits and best plan agree (ad_68 $72). | calculate > submit (case_494_x5.jsonl) |
| case_499 | PASS | Records, limits and best plan agree (ad_41 $160). | calculate > submit (case_494_x5.jsonl) |
| case_500 | PASS | Records, limits and best plan agree (ad_139 $75, ad_140 $55). | calculate > inspect_creative x2 > submit (case_500_x1.jsonl) |
| case_501 | PASS | Records, limits and best plan agree (ad_164 $140). | referee_test > calculate > submit (case_500_x5.jsonl) |
| case_502 | PASS | Records, limits and best plan agree (ad_01 $120). | open_reference > calculate > submit (case_500_x5.jsonl) |
| case_503 | PASS | Records, limits and best plan agree (ad_186 $125). | referee_test > calculate x2 > submit (case_500_x5.jsonl) |
| case_505 | PASS | Records, limits and best plan agree (ad_117 $75, ad_118 $35). | calculate > submit x2 (case_500_x5.jsonl) |
| case_507 | PASS | Records, limits and best plan agree (ad_37 $155). | calculate > submit (case_507_x5.jsonl) |
| case_510 | PASS | Records, limits and best plan agree (ad_132 $120). | calculate > submit (case_507_x5.jsonl) |
| case_512 | PASS | Records, limits and best plan agree (ad_11 $62, ad_11 $35). | calculate > submit x2 (case_507_x5.jsonl) |
| case_513 | PASS | Records, limits and best plan agree (nothing can be funded). | inspect_creative x2 > calculate > submit (case_507_x5.jsonl) |
| case_514 | PASS | Records, limits and best plan agree (ad_93 $62). | calculate > submit (case_507_x5.jsonl) |
| case_515 | PASS | Records, limits and best plan agree (ad_72 $85, ad_71 $65). | calculate > submit (case_515_x5.jsonl) |
| case_516 | PASS | Records, limits and best plan agree (ad_11 $125). The blind reviewer also signs off ad_11. | inspect_creative x3 > calculate > submit x2 (case_515_x5.jsonl) |
| case_517 | PASS | Records, limits and best plan agree (ad_33 $150). | open_reference > calculate > submit (case_515_x5.jsonl) |
| case_518 | PASS | Records, limits and best plan agree (ad_127 $160). | calculate x2 > submit (case_515_x5.jsonl) |
| case_519 | PASS | Records, limits and best plan agree (ad_24 $140). | calculate > submit (case_515_x5.jsonl) |
| case_520 | PASS | Records, limits and best plan agree (ad_13 $123). | calculate > submit (case_520_x5.jsonl) |
| case_521 | PASS | Records, limits and best plan agree (ad_75 $155). | calculate > submit (case_520_x5.jsonl) |
| case_522 | PASS | Records, limits and best plan agree (ad_93 $62). | calculate > submit (case_520_x5.jsonl) |
| case_523 | PASS | Records, limits and best plan agree (ad_85 $70, ad_86 $35). | calculate > submit x2 (case_520_x5.jsonl) |
| case_525 | PASS | Records, limits and best plan agree (ad_108 $70). | calculate > submit (case_520_x5.jsonl) |
| case_526 | PASS | Records, limits and best plan agree (ad_97 $65, ad_98 $35). | calculate > submit x2 (case_526_x5.jsonl) |
| case_528 | PASS | Records, limits and best plan agree (ad_174 $130). | referee_test > calculate > submit x2 (case_526_x5.jsonl) |
| case_529 | PASS | Records, limits and best plan agree (ad_93 $62, ad_93 $35). | calculate > submit x2 (case_526_x5.jsonl) |
| case_531 | PASS | Records, limits and best plan agree (ad_177 $140). | referee_test > calculate > submit x2 (case_526_x5.jsonl) |
| case_532 | PASS | Records, limits and best plan agree (ad_11 $125). | calculate > submit (case_526_x5.jsonl) |
| case_533 | PASS | Records, limits and best plan agree (ad_41 $60, ad_42 $90). | calculate > submit x3 (case_533_x5.jsonl) |
| case_534 | PASS | Records, limits and best plan agree (ad_131 $120). | open_reference > calculate > submit (case_533_x5.jsonl) |
| case_535 | PASS | Records, limits and best plan agree (ad_63 $140). | calculate > submit (case_533_x5.jsonl) |
| case_536 | PASS | Records, limits and best plan agree (ad_204 $140). The blind reviewer also signs off ad_204. | referee_test > inspect_creative x2 > calculate x3 > submit x3 (case_536_x1.jsonl) |
| case_537 | PASS | Records, limits and best plan agree (ad_55 $65, ad_55 $35). | calculate > submit x2 (case_533_x5.jsonl) |
| case_538 | PASS | Records, limits and best plan agree (ad_23 $135). | calculate > submit x2 (case_538_x5.jsonl) |
| case_539 | PASS | Records, limits and best plan agree (ad_143 $120). | referee_test > calculate > submit (case_538_x5.jsonl) |
| case_541 | PASS | Records, limits and best plan agree (ad_139 $130). | referee_test > calculate > submit x2 (case_538_x5.jsonl) |
| case_542 | PASS | Records, limits and best plan agree (ad_108 $140). | calculate > submit (case_538_x5.jsonl) |
| case_543 | PASS | Records, limits and best plan agree (ad_85 $120). | calculate > submit x2 (case_538_x5.jsonl) |
| case_544 | PASS | Records, limits and best plan agree (ad_117 $150). | calculate > submit (case_544_x5.jsonl) |
| case_545 | PASS | Records, limits and best plan agree (ad_98 $65). | calculate > submit (case_544_x5.jsonl) |
| case_546 | PASS | Records, limits and best plan agree (ad_29 $72, ad_29 $35). | judge_evidence > calculate > submit x2 (case_544_x5.jsonl) |
| case_547 | PASS | Records, limits and best plan agree (ad_124 $155). | calculate x2 > submit (case_544_x5.jsonl) |
| case_548 | PASS | Records, limits and best plan agree (ad_113 $145). | calculate > submit x2 (case_544_x5.jsonl) |
| case_550 | PASS | Records, limits and best plan agree (ad_145 $125). | referee_test > inspect_creative > calculate > submit (case_550_x5.jsonl) |
| case_551 | PASS | Records, limits and best plan agree (ad_136 $125). | calculate > submit (case_550_x5.jsonl) |
| case_552 | PASS | Records, limits and best plan agree (ad_63 $70, ad_64 $35). | judge_evidence > calculate > submit x2 (case_550_x5.jsonl) |
| case_553 | PASS | Records, limits and best plan agree (ad_139 $130). | calculate > submit (case_550_x5.jsonl) |
| case_554 | PASS | Records, limits and best plan agree (ad_114 $145). | calculate > submit x2 (case_550_x5.jsonl) |
| case_555 | PASS | Records, limits and best plan agree (ad_64 $70). | calculate > submit (case_555_x5.jsonl) |
| case_556 | PASS | Records, limits and best plan agree (ad_28 $72, ad_29 $35). | judge_evidence > calculate > submit x2 (case_555_x5.jsonl) |
| case_557 | PASS | Records, limits and best plan agree (ad_51 $62). | calculate > submit (case_555_x5.jsonl) |
| case_559 | PASS | Records, limits and best plan agree (ad_51 $62). | calculate > submit (case_555_x5.jsonl) |
| case_561 | PASS | Records, limits and best plan agree (ad_67 $145). | referee_test > calculate > submit x2 (case_555_x5.jsonl) |
| case_562 | PASS | Records, limits and best plan agree (ad_54 $130). | calculate > submit (case_562_x5.jsonl) |
| case_565 | PASS | Records, limits and best plan agree (ad_184 $120). | referee_test > calculate > submit (case_562_x5.jsonl) |
| case_567 | PASS | Records, limits and best plan agree (ad_37 $155). | calculate > submit (case_562_x5.jsonl) |
| case_568 | PASS | Records, limits and best plan agree (ad_09 $125). | calculate > submit (case_562_x5.jsonl) |
| case_569 | PASS | Records, limits and best plan agree (ad_51 $125). | calculate > submit (case_562_x5.jsonl) |
| case_570 | PASS | Records, limits and best plan agree (ad_12 $130). | inspect_creative x2 > calculate > submit x2 (case_570_x5.jsonl) |
| case_571 | PASS | Records, limits and best plan agree (ad_23 $67). | calculate > submit x3 (case_570_x5.jsonl) |
| case_572 | PASS | Records, limits and best plan agree (ad_131 $120). The blind reviewer also signs off ad_131. | inspect_creative x2 > calculate > submit x2 (case_570_x5.jsonl) |
| case_573 | PASS | Records, limits and best plan agree (ad_113 $145). | open_reference > calculate > submit (case_570_x5.jsonl) |
| case_574 | PASS | Records, limits and best plan agree (ad_33 $150). | calculate > submit (case_570_x5.jsonl) |
| case_575 | PASS | Records, limits and best plan agree (ad_34 $75, ad_34 $35). | judge_evidence > calculate > submit x2 (case_575_x5.jsonl) |
| case_576 | PASS | Records, limits and best plan agree (ad_61 $67). | calculate > submit (case_575_x5.jsonl) |
| case_577 | PASS | Records, limits and best plan agree (ad_51 $125). | calculate > submit (case_575_x5.jsonl) |
| case_578 | PASS | Records, limits and best plan agree (ad_108 $70). | calculate > submit x2 (case_575_x5.jsonl) |
| case_579 | PASS | Records, limits and best plan agree (ad_210 $140). The blind reviewer also signs off ad_210. | referee_test > inspect_creative x2 > calculate > submit (case_575_x5.jsonl) |
| case_580 | PASS | Records, limits and best plan agree (ad_82 $160). | calculate > submit (case_580_x5.jsonl) |
| case_581 | PASS | Records, limits and best plan agree (ad_67 $145). The blind reviewer also signs off ad_67. | inspect_creative x2 > calculate x2 > submit x2 (case_581_x1.jsonl) |
| case_582 | PASS | Records, limits and best plan agree (ad_72 $150). | open_reference > judge_evidence > calculate > submit (case_580_x5.jsonl) |
| case_584 | PASS | Records, limits and best plan agree (ad_42 $80, ad_42 $35). | judge_evidence > calculate > submit (case_580_x5.jsonl) |
| case_585 | PASS | Records, limits and best plan agree (ad_118 $75, ad_118 $35). | judge_evidence > calculate > submit (case_580_x5.jsonl) |
| case_586 | PASS | Records, limits and best plan agree (ad_75 $139). | calculate > submit (case_586_x5.jsonl) |
| case_587 | PASS | Records, limits and best plan agree (ad_58 $135). | open_reference > calculate > submit (case_586_x5.jsonl) |
| case_588 | PASS | Records, limits and best plan agree (ad_218 $125). The blind reviewer also signs off ad_218. | referee_test > inspect_creative x2 > judge_evidence > calculate > submit (case_586_x5.jsonl) |
| case_589 | PASS | Records, limits and best plan agree (ad_50 $125). | calculate > submit (case_586_x5.jsonl) |
| case_590 | PASS | Records, limits and best plan agree (ad_131 $120). | calculate > submit (case_586_x5.jsonl) |
| case_591 | PASS | Records, limits and best plan agree (ad_124 $77, ad_124 $35). | judge_evidence > calculate > submit x2 (case_591_x5.jsonl) |
| case_592 | PASS | Records, limits and best plan agree (ad_75 $69, ad_76 $78). | calculate > plan_test x3 > submit x2 (case_591_x5.jsonl) |
| case_593 | PASS | Records, limits and best plan agree (ad_139 $130). | calculate > submit (case_591_x5.jsonl) |
| case_595 | PASS | Records, limits and best plan agree (ad_71 $150). The blind reviewer also signs off ad_71. | inspect_creative x2 > calculate > submit x2 (case_591_x5.jsonl) |
| case_596 | PASS | Records, limits and best plan agree (ad_41 $160). | referee_test > calculate > submit x2 (case_591_x5.jsonl) |
| case_597 | PASS | Records, limits and best plan agree (ad_11 $62). | calculate > submit (case_597_x5.jsonl) |
| case_598 | PASS | Records, limits and best plan agree (ad_33 $60, ad_34 $82). | calculate > plan_test x2 > submit x2 (case_597_x5.jsonl) |
| case_599 | PASS | Records, limits and best plan agree (ad_58 $135). The blind reviewer also signs off ad_58. | inspect_creative x3 > calculate > submit x3 (case_597_x5.jsonl) |
| case_600 | PASS | Records, limits and best plan agree (ad_63 $50, ad_64 $80). | calculate > submit x2 (case_597_x5.jsonl) |
| case_601 | PASS | Records, limits and best plan agree (ad_13 $130). | open_reference > calculate > submit (case_597_x5.jsonl) |
| case_602 | PASS | Records, limits and best plan agree (ad_131 $120). | calculate > submit (case_602_x5.jsonl) |
| case_603 | PASS | Records, limits and best plan agree (ad_67 $145). | calculate > submit (case_602_x5.jsonl) |
| case_604 | PASS | Records, limits and best plan agree (ad_71 $150). | calculate > submit x2 (case_602_x5.jsonl) |
| case_605 | PASS | Records, limits and best plan agree (ad_68 $72, ad_68 $35). | judge_evidence > calculate > submit x3 (case_602_x5.jsonl) |
| case_606 | PASS | Records, limits and best plan agree (ad_50 $125). | open_reference > calculate > submit (case_602_x5.jsonl) |
| case_607 | PASS | Records, limits and best plan agree (ad_37 $155). | open_reference > judge_evidence > calculate > submit x2 (case_607_x5.jsonl) |
| case_608 | PASS | Records, limits and best plan agree (ad_29 $145). | calculate > submit x2 (case_607_x5.jsonl) |
| case_609 | PASS | Records, limits and best plan agree (ad_140 $65). | calculate > submit x2 (case_607_x5.jsonl) |
| case_610 | PASS | Records, limits and best plan agree (ad_123 $155). The blind reviewer also signs off ad_123. | inspect_creative x3 > calculate x5 > submit x2 (case_607_x5.jsonl) |
| case_611 | PASS | Records, limits and best plan agree (ad_135 $125). | calculate > submit x2 (case_607_x5.jsonl) |
| case_612 | FAIL | Decision: the signed handoff separates two variants, but the agent approved 2 of them | referee_test > inspect_creative x2 > calculate x2 > submit x2 (case_612_x5.jsonl) |
| case_613 | PASS | Records, limits and best plan agree (ad_180 $145). | referee_test > calculate > submit x2 (case_612_x5.jsonl) |
| case_614 | PASS | Records, limits and best plan agree (ad_21 $116). | inspect_creative x2 > calculate > submit (case_612_x5.jsonl) |
| case_617 | PASS | Records, limits and best plan agree (ad_92 $125). | calculate > submit x2 (case_612_x5.jsonl) |
| case_618 | PASS | Records, limits and best plan agree (ad_41 $95, ad_42 $65). | calculate > submit x3 (case_612_x5.jsonl) |
| case_619 | PASS | Records, limits and best plan agree (ad_82 $80). | calculate > submit (case_619_x5.jsonl) |
| case_620 | PASS | Records, limits and best plan agree (ad_64 $70, ad_64 $35). | judge_evidence > calculate > submit x3 (case_619_x5.jsonl) |
| case_621 | PASS | Records, limits and best plan agree (ad_85 $120). | calculate > submit (case_619_x5.jsonl) |
| case_622 | PASS | Records, limits and best plan agree (ad_97 $130). | calculate > submit (case_619_x5.jsonl) |
| case_624 | PASS | Records, limits and best plan agree (ad_117 $150). | calculate > submit (case_619_x5.jsonl) |
| case_625 | PASS | Records, limits and best plan agree (ad_76 $128). | inspect_creative x2 > calculate > submit (case_625_x5.jsonl) |
| case_626 | PASS | Records, limits and best plan agree (ad_81 $160). | calculate x2 > submit (case_625_x5.jsonl) |
| case_627 | PASS | Records, limits and best plan agree (ad_203 $130). The blind reviewer also signs off ad_203. | referee_test > inspect_creative x2 > calculate x2 > submit x2 (case_627_x1.jsonl) |
| case_628 | PASS | Records, limits and best plan agree (ad_81 $60, ad_82 $90). | calculate > submit x2 (case_625_x5.jsonl) |
| case_629 | PASS | Records, limits and best plan agree (ad_76 $77). | calculate > submit (case_625_x5.jsonl) |
| case_631 | PASS | Records, limits and best plan agree (ad_97 $80, ad_98 $50). | calculate > submit (case_631_x5.jsonl) |
| case_632 | PASS | Records, limits and best plan agree (ad_168 $155). | referee_test > calculate > submit x2 (case_631_x5.jsonl) |
| case_634 | PASS | Records, limits and best plan agree (ad_37 $155). | calculate > submit (case_631_x5.jsonl) |
| case_635 | PASS | Records, limits and best plan agree (ad_139 $130). | calculate > submit (case_631_x5.jsonl) |
| case_638 | PASS | Records, limits and best plan agree (ad_188 $150). | referee_test > inspect_creative x2 > calculate x2 > submit x2 (case_631_x5.jsonl) |
| case_639 | PASS | Records, limits and best plan agree (nothing can be funded). | referee_test > inspect_creative x2 > calculate > submit x2 (case_639_x5.jsonl) |
| case_640 | PASS | Records, limits and best plan agree (ad_189 $120). | referee_test > calculate > submit (case_639_x5.jsonl) |
| case_641 | PASS | Records, limits and best plan agree (ad_190 $120). | referee_test > calculate > submit (case_639_x5.jsonl) |
| case_642 | PASS | Records, limits and best plan agree (ad_107 $140). | referee_test > calculate > submit x2 (case_639_x5.jsonl) |
| case_643 | PASS | Records, limits and best plan agree (ad_107 $140). | referee_test > calculate > submit (case_639_x5.jsonl) |
