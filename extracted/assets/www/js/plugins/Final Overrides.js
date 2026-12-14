/*:
 * @plugindesc Final Overrides Plugin
 * @author kin-kun
 *
 * @help Plugin to override specific commands
 * This should be the last plugin loaded
 * 
 * Show all lines of a message quickly \>\>
 * 
 * Used Yanfly Message Core as reference
 */

/*jshint esversion: 6 */

var Imported = Imported || {}; // jshint ignore:line
Imported.FinalOverrides = "1.0";
var FinalOverrides = FinalOverrides || {}; // jshint ignore:line

(function ($) {
	"use strict"; 

	// kinkun.FinalOverrides._Window_Base_convertEscapeCharacters = Window_Base.prototype.convertEscapeCharacters;
	// Window_Base.prototype.convertEscapeCharacters = function (text) {

	// 	text = kinkun.FinalOverrides._Window_Base_convertEscapeCharacters.call(this, text);
	// 	text = this.convertExtra(text);
	// 	return text;
	// };

	// Window_Base.prototype.convertExtra = function (text) {
	// 	// Font Codes
	// 	text = text.replace(/\x1bFR/gi, '\x1bF[0]');
	// 	text = text.replace(/\x1bFB/gi, '\x1bF[1]');
	// 	text = text.replace(/\x1bFI/gi, '\x1bF[2]');

	// 	return text;
	// };


	// kinkun.FinalOverrides._Window_Base_processEscapeCharacter =
	// 	Window_Base.prototype.processEscapeCharacter;
	// Window_Base.prototype.processEscapeCharacter = function (code, textState) {
	// 	switch (code) {
	// 		case 'F':
	// 			let id = this.obtainEscapeParam(textState);
	// 			if (id === 0) {
	// 				$gameSystem.initMessageFontSettings();
	// 				this.resetFontSettings();
	// 			}
	// 			if (id === 1) this.contents.fontBold = !this.contents.fontBold;
	// 			if (id === 2) this.contents.fontItalic = !this.contents.fontItalic;
	// 			break;
	// 		case 'FS':
	// 			let size = this.obtainEscapeParam(textState);
	// 			this.contents.fontSize = size;
	// 			break;
	// 		case 'OC':
	// 			let color = this.obtainEscapeParam(textState);
	// 			this.contents.outlineColor = this.textColor(color);
	// 			break;
	// 		case 'OW':
	// 			this.contents.outlineWidth = this.obtainEscapeParam(textState);
	// 			break;
	// 		case 'PX':
	// 			textState.x = this.obtainEscapeParam(textState);
	// 			break;
	// 		case 'PY':
	// 			textState.y = this.obtainEscapeParam(textState);
	// 			break;
	// 		default:
	// 			kinkun.FinalOverrides._Window_Base_processEscapeCharacter.call(this,
	// 				code, textState);
	// 			break;
	// 	}
	// };

	$._processEscapeCharacter = Window_Message.prototype.processEscapeCharacter;
	Window_Message.prototype.processEscapeCharacter = function (code, textState) {
		switch (code) {
			case '>':
				if(this._lineShowFast)
				this._lineShowFastAll = true;
				break;
			case '<':
				if(this._lineShowFast)
				this._lineShowFastAll = false;
				break;
		}
		$._processEscapeCharacter.call(this, code, textState);
	};

	$._processNewLine = Window_Message.prototype.processNewLine;
	Window_Message.prototype.processNewLine = function (textState) {
		$._processNewLine.call(this, textState);
		this._lineShowFast = this._lineShowFastAll || false;
	};

	$._startMessage = Window_Message.prototype.startMessage;
	Window_Message.prototype.startMessage = function (textState) {
		this._lineShowFastAll = false;
		$._startMessage.call(this, textState);
	};

	/*
	 * Look specifically for \n (lowercase) and return the
	 * code N so it is treated as a newline.
   	 */
	$._obtainEscapeCode = Window_Base.prototype.obtainEscapeCode;
	Window_Base.prototype.obtainEscapeCode = function (textState) {
		let regExp = /^n/;
		let arr = regExp.exec(textState.text.slice(textState.index + 1));
		if (arr) {
			textState.index += arr[0].length + 1;
			return "N";
		} else {
			return $._obtainEscapeCode(textState);
		}
	};
})(FinalOverrides);