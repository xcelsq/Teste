/*:
 * @plugindesc Overrides Plugin
 * @author kin-kun
 * 
 *
 * @param Item Width
 * @text Minimum width per column of the item list
 * @type number
 * @default 200
 * @min 10
 * @max 600
 *
 * @param Skill Width
 * @text Minimum width per column of the skill list
 * @type number
 * @default 200
 * @min 10
 * @max 600
 *
 * @help Plugin to override specific commands
 * This should be the first plugin loaded
 * 
 * Should pull things out into parameters but not ready for that yet
 */

/*jshint esversion: 6 */

var Imported = Imported || {}; // jshint ignore:line
Imported.InitialOverrides = "1.0";
var InitialOverrides = InitialOverrides || {}; // jshint ignore:line

(function ($) {
	"use strict";

	$.m_itemWidth = PluginManager.parameters('Initial Overrides')['Item Width'] || 200;
	$.m_skillWidth = PluginManager.parameters('Initial Overrides')['Skill Width'] || 200;

	$._itemListSetCategory = Window_ItemList.prototype.setCategory;
	Window_ItemList.prototype.setCategory = function (category) {
		$._itemListSetCategory.call(this, category);
		this.ensureCursorVisible();
	};

	Window_EquipSlot.prototype.drawItem = function (index) {
		if (this._actor) {
			let rect = this.itemRectForText(index);
			this.changeTextColor(this.systemColor());
			this.changePaintOpacity(this.isEnabled(index));
			this.drawText(this.slotName(index), rect.x, rect.y, 20, this.lineHeight());
			this.drawItemName(this._actor.equips()[index], rect.x + 20, rect.y);
			this.changePaintOpacity(true);
		}
	};

	Window_ItemList.prototype.maxCols = function ()
	{
		let cols = Math.floor(this._width / $.m_itemWidth);
		if (cols < 1)
			return 1;
		return cols;
	};

	Window_SkillList.prototype.maxCols = function ()
	{
		let cols = Math.floor(this._width / $.m_skillWidth);
		if (cols < 1)
			return 1;
		return cols;
	};

	Window_SavefileList.prototype.drawCharacter = function (characterName, characterIndex, x, y) {
		let bitmap = ImageManager.loadCharacter(characterName);
		let pw = bitmap.width / 12;
		let ph = bitmap.height / 8;
		let n = characterIndex;
		let sx = (n % 4 * 3 + 1) * pw;
		let sy = (Math.floor(n / 4) * 4) * ph;
		this.contents.blt(bitmap, sx, sy, pw, (ph / 2) - 3, x - pw / 2, y - (ph / 2) - 3);
	};

	Window_SavefileList.prototype.drawPlaytime = function (info, x, y, width) {
		if (info.playtime) {
			this.drawText(info.playtime, x, y, width, 'left');
		}
	};

	Window_SavefileList.prototype.drawFileId = function (id, x, y) {
		let name = '' + id;
		let lineHeight = this.lineHeight() / 4;
		if (id < 100)
			name = ' ' + name;
		if (id < 10)
			name = ' ' + name;
		this.drawText(TextManager.file + ' ' + name, x + 35, y + lineHeight - 3, 60);
	};

	Window_SavefileList.prototype.drawContents = function (info, rect, valid) {
		let bottom = rect.y + rect.height + 4;
		if (rect.width >= 420) {
			this.drawGameTitle(info, rect.x + 145, rect.y - 4, rect.width - 145);
			if (valid) {
				this.drawPartyCharacters(info, rect.x + 120, bottom - 4);
			}
		}
		let lineHeight = this.lineHeight();
		let y2 = bottom - lineHeight;
		this.drawPlaytime(info, rect.x + 145, y2, rect.width - 145);
	};

	Window_SavefileList.prototype.maxVisibleItems = function () {
		return 6;
	};
})(InitialOverrides);