-- Yazi's preset components (`yazi-plugin/preset/components/{entity,linemode}.lua`)
-- return a single plain space for unhovered rows but paint
-- `[indicator] padding` on the hovered row with `style_rev()`, whose background is
-- the app background. Two consequences:
--
--   * the hovered row and the other rows can end up with different widths, so the
--     icon jumps sideways while navigating;
--   * the padding cells are carved out of the highlight, so the icon sits flush
--     against the left edge of the selection box.
--
-- Return the configured padding for every row and leave it unstyled so the cells
-- inherit the row style: the padding then becomes inset inside the selection box
-- and the columns stay aligned.

function Entity:padding()
	return th.indicator.padding.open
end

function Linemode:padding()
	local text = th.indicator.padding.close
	if self._file.is_hovered then
		return ui.Span(text):style(Entity:new(self._file):style())
	end
	return text
end
