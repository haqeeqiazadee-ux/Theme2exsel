import { describe, expect, it } from 'vitest';
import { publishVerifiedPolicyAnswer, ruleRoute, verifyPolicyAnswer } from '../src/graph';

describe('backlog item 2: only whole short policy phrases route directly to policy', () => {
  it('keeps all sixteen round-two reviewed routing results', () => {
    const routes = new Map([
      ['exchange', 'policy'],
      ['exchange server 2019', 'search'],
      ['credit', 'policy'],
      ['credit card reader', 'search'],
      ['repair', 'policy'],
      ['laptop repair kit', 'search'],
      ['wrong item', 'policy'],
      ['refund', 'policy'],
      ['return label', 'policy'],
      ['warranty', 'policy'],
      ['hp warranty extension', 'search'],
      ['return label printer', 'search'],
      ['exchange server warranty', 'search'],
      ['refund barcode scanner', 'search'],
      ['repair laptop', 'search'],
      ['wrong item tracker', 'search'],
    ] as const);

    for (const [query, route] of routes) expect(ruleRoute(query, false), query).toBe(route);
  });

  it('routes only the whole short phrase or its contextual policy form', () => {
    expect(ruleRoute('wrong item tracker', false)).toBe('search');
    expect(ruleRoute('wrong item', false)).toBe('policy');
    expect(ruleRoute('i got the wrong item', false)).toBe('policy');
  });
});

describe('backlog items 7 and 8: publish verified extracts only', () => {
  const url = 'https://example.test/returns';

  it('V1 publishes the source sentence, not the model wording "two weeks"', () => {
    const hits = [{ url, heading: 'Returns', text: 'Returns are allowed within 14 days.' }];
    const result = publishVerifiedPolicyAnswer(`Returns are allowed for two weeks. "Returns are allowed within 14 days" [${url}]`, hits);

    expect(result).toEqual({ draft: `Our published policy says: "Returns are allowed within 14 days." [${url}]`, citations: [url] });
    expect(result?.draft).not.toContain('two weeks');
  });

  it('V2 publishes the source sentence for a correct negative paraphrase', () => {
    const hits = [{ url, heading: 'Returns', text: 'No fee applies to returns.' }];
    expect(publishVerifiedPolicyAnswer(`You do not need to pay a fee. "No fee applies to returns" [${url}]`, hits)).toEqual({
      draft: `Our published policy says: "No fee applies to returns." [${url}]`,
      citations: [url],
    });
  });

  it('V3 ignores a customer-provided amount outside a valid quotation', () => {
    const hits = [{ url, heading: 'Returns', text: 'Returns are allowed within 14 days.' }];
    expect(publishVerifiedPolicyAnswer(`You mentioned £50. "Returns are allowed within 14 days" [${url}]`, hits)).toEqual({
      draft: `Our published policy says: "Returns are allowed within 14 days." [${url}]`,
      citations: [url],
    });
  });

  it('V4 drops a contradictory unquoted sentence', () => {
    const hits = [{ url, heading: 'Returns', text: 'Returns allowed within 5 days. No fee applies.' }];
    const result = publishVerifiedPolicyAnswer(`A fee applies. "Returns allowed within 5 days" [${url}]`, hits);

    expect(result?.draft).toBe(`Our published policy says: "Returns allowed within 5 days." [${url}]`);
    expect(result?.draft).not.toContain('A fee applies');
  });

  it('V5 restores the complete source sentence when the quotation drops a condition', () => {
    const hits = [{ url, heading: 'Returns', text: 'Returns are allowed within 5 days for unused goods.' }];
    expect(publishVerifiedPolicyAnswer(`Returns are allowed within 5 days. "Returns are allowed within 5 days" [${url}]`, hits)?.draft).toContain(
      'for unused goods',
    );
  });

  it('V6 keeps each source sentence tied to its own citation marker', () => {
    const feeUrl = 'https://example.test/fees';
    const hits = [
      { url, heading: 'Returns', text: 'Returns are allowed within 5 days for unused goods.' },
      { url: feeUrl, heading: 'Fees', text: 'No fee applies to returns.' },
    ];
    const result = publishVerifiedPolicyAnswer(
      `"Returns are allowed within 5 days" [${url}] "No fee applies to returns" [${feeUrl}]`,
      hits,
    );

    expect(result).toEqual({
      draft: `Our published policy says: "Returns are allowed within 5 days for unused goods." [${url}] "No fee applies to returns." [${feeUrl}]`,
      citations: [url, feeUrl],
    });
    expect(result?.draft).not.toContain('unused goods. No fee applies');
  });

  it('rejects an empty normalised quotation such as an ellipsis', () => {
    const hits = [{ url, heading: 'Returns', text: 'Returns are allowed within 5 days.' }];
    expect(verifyPolicyAnswer(`"Returns are allowed within 5 days" [${url}] and "..." [${url}]`, hits).ok).toBe(false);
    expect(publishVerifiedPolicyAnswer(`"Returns are allowed within 5 days" [${url}] and "..." [${url}]`, hits)).toBeNull();
  });

  it('accepts and publishes two normal quotations', () => {
    const hits = [{ url, heading: 'Returns', text: 'Returns are allowed within 5 days. No fee applies to returns.' }];
    expect(
      publishVerifiedPolicyAnswer(`"Returns are allowed within 5 days" [${url}] and "No fee applies to returns" [${url}]`, hits),
    ).toEqual({
      draft: `Our published policy says: "Returns are allowed within 5 days." [${url}] "No fee applies to returns." [${url}]`,
      citations: [url],
    });
  });

  const sentenceCases = [
    ['£2.50', 'Returns cost £2.50 for opened goods.', 'Returns cost £2.50 for opened goods'],
    ['e.g.', 'Returns may be refused, e.g. for opened goods.', 'Returns may be refused, e.g. for opened goods'],
    ['U.K.', 'Returns from the U.K. require approval.', 'Returns from the U.K. require approval'],
    ['Ltd.', 'Returns to Example Ltd. require approval.', 'Returns to Example Ltd. require approval'],
    ['initials', 'Ask A. B. Smith to approve the return.', 'Ask A. B. Smith to approve the return'],
    ['No. 5', 'Condition No. 5 applies to opened goods.', 'Condition No. 5 applies to opened goods'],
    ['3.5 kg', 'Goods above 3.5 kg require approval.', 'Goods above 3.5 kg require approval'],
    ['URL', 'Start a return at https://example.test/returns before shipping.', 'Start a return at https://example.test/returns before shipping'],
    ['e-mail', 'E-mail returns@example.test before shipping.', 'E-mail returns@example.test before shipping'],
  ] as const;

  it.each(sentenceCases)('%s publishes the complete source sentence', (_name, source, quotation) => {
    const result = publishVerifiedPolicyAnswer(`"${quotation}" [${url}]`, [{ url, heading: 'Returns', text: source }]);
    expect(result).toEqual({ draft: `Our published policy says: "${source}" [${url}]`, citations: [url] });
    expect(result).not.toBeNull();
    expect(JSON.stringify(result)).not.toContain('policy_unverified');
  });

  it('publishes the enclosing bulleted line when the extract has no sentence punctuation', () => {
    const source = ['Returns', '- unopened goods within fourteen days', '- contact sales'].join('\n');
    expect(publishVerifiedPolicyAnswer(`"unopened goods within fourteen days" [${url}]`, [{ url, heading: 'Returns', text: source }])).toEqual({
      draft: `Our published policy says: "- unopened goods within fourteen days" [${url}]`,
      citations: [url],
    });
  });

  it('publishes both complete sentences when a quotation spans them', () => {
    const source = 'Contact sales first. Keep proof of postage. Refunds follow review.';
    expect(publishVerifiedPolicyAnswer(`"Contact sales first. Keep proof of postage" [${url}]`, [{ url, heading: 'Returns', text: source }])).toEqual({
      draft: `Our published policy says: "Contact sales first. Keep proof of postage." [${url}]`,
      citations: [url],
    });
  });

  it('falls back to the exact verified quotation when no whole sentence, line or paragraph contains it', () => {
    const source = 'Keep unopened\n\ngoods for return';
    expect(publishVerifiedPolicyAnswer(`"unopened goods for return" [${url}]`, [{ url, heading: 'Returns', text: source }])).toEqual({
      draft: `Our published policy says: "unopened\n\ngoods for return" [${url}]`,
      citations: [url],
    });
  });
});
