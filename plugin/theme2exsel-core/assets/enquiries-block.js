/**
 * theme2exsel Core - "Trade enquiry form" block (editor). No build step: plain ES5 on the WordPress globals.
 * The block is dynamic: modules/enquiries.php renders it, and the editor shows that server render.
 */
(function (wp) {
  'use strict';
  if (!wp || !wp.blocks || !wp.element) return;
  var el = wp.element.createElement;
  var __ = wp.i18n.__;
  var be = wp.blockEditor || {};
  var InspectorControls = be.InspectorControls;
  var useBlockProps = be.useBlockProps;
  var PanelBody = wp.components.PanelBody;
  var SelectControl = wp.components.SelectControl;
  var ServerSideRender = wp.serverSideRender;

  wp.blocks.registerBlockType('theme2exsel-core/enquiry', {
    apiVersion: 3,
    title: __('Trade enquiry form', 'theme2exsel-core'),
    description: __('Quote requests and product questions with a reference number, sent to the store email.', 'theme2exsel-core'),
    category: 'widgets',
    icon: 'email-alt',
    attributes: { type: { type: 'string', default: '' } },
    supports: { html: false },
    edit: function (props) {
      var blockProps = useBlockProps ? useBlockProps() : {};
      return el('div', blockProps,
        InspectorControls && el(InspectorControls, null,
          el(PanelBody, { title: __('Form', 'theme2exsel-core') },
            el(SelectControl, {
              label: __('Form type', 'theme2exsel-core'),
              value: props.attributes.type,
              options: [
                { label: __('From the link (quote by default)', 'theme2exsel-core'), value: '' },
                { label: __('Quote request', 'theme2exsel-core'), value: 'quote' },
                { label: __('Product question', 'theme2exsel-core'), value: 'question' },
                { label: __('Contact message', 'theme2exsel-core'), value: 'contact' }
              ],
              onChange: function (v) { props.setAttributes({ type: v }); }
            })
          )
        ),
        ServerSideRender
          ? el(ServerSideRender, { block: 'theme2exsel-core/enquiry', attributes: props.attributes })
          : el('p', null, __('Trade enquiry form', 'theme2exsel-core'))
      );
    },
    save: function () { return null; }
  });
}(window.wp));
