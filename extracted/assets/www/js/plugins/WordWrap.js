/*:
 * @param OrphanMinWordCount
    @type number
    @default 3
 */
/*
Word-wrapping algorithm based off one made as an alt implementation of Yanfly's.
Altered to work with Futokoro's ExMessageWindow2 plugin

Author: AzureArtism
*/
(function()
{
    var pluginName = "WordWrap";
    var params = PluginManager.parameters(pluginName);

    var orphanMinWordCount = parseInt(params['OrphanMinWordCount']);
    var lineBreakTag = "<br>";

    Window_Message.prototype.wordWrapWidth = function()
    {
        if (this.hasMugshot()) 
            return this.tightWrapWidth();
        else
            return this.fullWrapWidth();
    };

    Window_Message.prototype.hasMugshot = function()
    {
        return this._gameMessage.faceName() !== '';
    };

    // Some of the default message window is offscreen, rather than
    // centered properly, so we have to account for that.
    Window_Message.prototype._widthMultiplier = 1;

    Window_Message.prototype.fullWrapWidth = function()
    {
        return this.contents.width * this._widthMultiplier;
    };

    Window_Message.prototype.tightWrapWidth = function()
    {
        return this.fullWrapWidth() - (Yanfly.Param.FaceWidth * 1.2);
    };

    Window_Message.prototype._gameMessage = $gameMessage;
    // ^So the new base startMessage works for both Game_Message and Game_MessageEx

    Window_Message.prototype.startMessage = function() {
        this._textState = {};
        this._textState.index = 0;

        // Certain control characters can mess with the wrapping. Given that they use these: 
        // > and <
        // let's remove them before any other escape chars are converted.
        var omittingSomeControlChars = RemoveLineDisplayControlChars(this._gameMessage.allText());
        this._textState.text = this.convertEscapeCharacters(omittingSomeControlChars);

        var preWrapText = this._textState.text;
        var wrappedText = this.WordWrap(preWrapText);
        this._textState.text = wrappedText;

        this.newPage(this._textState);
        this.updatePlacement();
        this.updateBackground();
        this.open();
    };

    /**
     * 
     * @param {*} text 
     */
    function RemoveLineDisplayControlChars(text)
    {
        var controlCharsRegex = /\\>|\\</gm;
        return text.replace(controlCharsRegex, "");
    }

    var alteredStartMessage = Window_Message.prototype.startMessage;
    Window_MessageEx.prototype.startMessage = function()
    {
        alteredStartMessage.call(this);
        this.activate(); 
    };

    Window_Message.prototype.WordWrap = function(text)
    {
        console.log("Word wrap func! Input:");
        console.log(text);

        text = TrimAndRemoveWhitespace(text);
        //console.log("Input when trimmed and whitespace removed:");
        //console.log(text);
        var inputIsJustWhitespace = text.trim().length == 0;
        if (inputIsJustWhitespace)
            return ' ';

        var nametag = GetNametagWithNewlineFrom(text);
        text = WithoutNametag(text);
        console.log("nametag is:");
        console.log(nametag);
        text = ReplaceNewlinesWithSpaces(text);
        //console.log("Text without nametag is:");
        //console.log(text);

        var lines = this.AsWordWrappedLines(text);
        //console.log("Word wrapped lines before rules:");
        //console.log(lines);
        lines = WithOrphanRuleApplied(lines);
        lines = WithParenthesisRuleApplied(lines);
        
        //console.log("Lines before join (without nametag):");
        //console.log(lines);
        var result = nametag + lines.join("\n");

        return result;
    }

    var colonWithNewline = ":\n";

    /**
     * 
     * @param {string} text 
     */
    function GetNametagWithNewlineFrom(text)
    {
        
        var colonIndex = text.indexOf(colonWithNewline);
        var hasColon = colonIndex >= 0;

        if (hasColon)
        {
            console.log("Found nametag with newline");
            return text.substr(0, colonIndex + colonWithNewline.length);
        }
        else
            return "";
    }

    function WithoutNametag(text)
    {
        var colonIndex = text.indexOf(colonWithNewline);
        var hasColon = colonIndex >= 0;

        if (hasColon)
            return text.substr(colonIndex + colonWithNewline.length)
        
        else
            return text;
    }

    /**
     * Returns a version of the passed text with the leading and trailing
     * whitespace trimmed out, all tabs turned to single spaces,
     * all double-spaces turned to single spaces, and all newlines removed.
     * @param {string} text 
     */
    function TrimAndRemoveWhitespace(text)
    {
        var removedLeadingAndTrailing = text.trim();
        var andWithoutMultiSpaces = WithoutMultiSpaces(removedLeadingAndTrailing);
        
        var result = andWithoutMultiSpaces;
        
        return result;
    }


    function WithoutMultiSpaces(str)
    {
        return str.replace(/\s\s+/gm, ' ');
    }

    function ReplaceNewlinesWithSpaces(text)
    {
        return text.replace(/\n+/gm, ' ');
    }

    Window_Message.prototype.AsWordWrappedLines = function(text)
    {
        //console.log("AsWordWrappedLines input:");
        //console.log(text);

        var words = text.split(' ');
        var lines = [];
        var currentLine = '';

        for (var i = 0; i < words.length; i++)
        {
            var currentWord = words[i];
            var wordIsLineBreakTag = IsLineBreakTag(currentWord);

            if (this.WouldCauseOverflow(currentLine, currentWord) || wordIsLineBreakTag)
            {
                lines.push(currentLine.trim()); // To remove the extra space at the end
                currentLine = '';
            }

            if (!wordIsLineBreakTag)
                currentLine += currentWord + ' ';
        }

        // For when there's something left in currentLine after the loop
        if (currentLine.length > 0)
            lines.push(currentLine.trim());
                
        return lines;
    };

    Window_Message.prototype.WouldCauseOverflow = function(currentLine, wordToAdd)
    {
        var lineWidth, wordWidth, combinedWidth, limit;
        
        //console.log("Wrapping precisely!");
        lineWidth = this.contents.measureTextWidth(currentLine);
        wordWidth = this.contents.measureTextWidth(wordToAdd);
        limit = this.wordWrapWidth();
        
        combinedWidth = lineWidth + wordWidth;

        return combinedWidth > limit;
    }

    /**
     * 
     * @param {string} text 
     */
    function IsLineBreakTag(text)
    {
        return text.toLowerCase() === lineBreakTag;
    }

    /**
     * Keeps the last line from having too few words, as per the param.
     * @param {string[]} lines 
     */
    function WithOrphanRuleApplied(lines)
    {
        var cannotApplyRule = lines.length == 1;
        if (cannotApplyRule)
            return lines;

        var linesCopy = lines.slice();

        // We're splitting the last two lines into words, to make it easier to
        // move things between them
        var lastLineSplit = lines[lines.length - 1].split(' ');
        var secondToLastLineSplit = lines[lines.length - 2].split(' ');

        while (lastLineSplit.length < orphanMinWordCount)
        {
            var wordToMove = secondToLastLineSplit.pop();
            lastLineSplit.unshift(wordToMove);
        }

        var lastLineFixed = lastLineSplit.join(' ');
        var secondToLastLineFixed = secondToLastLineSplit.join(' ');

        linesCopy[linesCopy.length - 1] = lastLineFixed;
        linesCopy[linesCopy.length - 2] = secondToLastLineFixed;

        return linesCopy;
    }

    /**
     * This assumes that there is no inter-textbox overflow involving the text in parentheses,
     * and that there's only one set of parentheses between the lines passed.
     * @param {string[]} lines 
     */
    function WithParenthesisRuleApplied(lines)
    {
        if (CannotApplyParenthesisRuleTo(lines))
            return lines;

        var linesCopy = lines.slice();
        var startParenLine = FindLineWithStartingParenthesis(lines);
        var startParenIndex = lines.indexOf(startParenLine);

        // Add the leading spaces to all lines after the one with
        // the starting parenthesis.
        for (var i = startParenIndex + 1; i < lines.length; i++)
        {
            var withLeadingSpace = ' ' + lines[i];
            linesCopy[i] = withLeadingSpace;
        }

        return linesCopy;
    }

    function CannotApplyParenthesisRuleTo(lines)
    {
        var startParenLine = FindLineWithStartingParenthesis(lines);

        var cannotApplyRule = lines.length == 1 || startParenLine == null;
        if (cannotApplyRule)
            return lines;
    }

    /**
     * This assumes that the starting parenthesis is at the beginning
     * of a line.
     * @param {string[]} lines 
     */
    function FindLineWithStartingParenthesis(lines)
    {
        for (var i = 0; i < lines.length; i++)
        {
            var currentLine = lines[i];
            if (currentLine[0] === '(')
                return currentLine;
        }

        return null;
    }

    // Altering the measureTextWidth so it doesn't count color codes,
    // and it handles \V correctly
    var oldMeasureTextWidth = Bitmap.prototype.measureTextWidth;
    var colorCodeRegex = /C\[[0-9]+\]/gm;
    var varCodeRegex = /V\[[0-9]+\]/gm;

    /**
     * 
     * @param {string} text 
     */
    function NewMeasureTextWidth(text)
    {
        text = text.replace(colorCodeRegex, "");
        text = text.replace(varCodeRegex, GetVariableValue);
        return oldMeasureTextWidth.call(this, text);
    }

    /**
     * @param {string} varTag 
     */
    function GetVariableValue(varTag)
    {
        var varIndex = parseInt(varTag.match(/[0-9]+/)[0]);
        return $gameVariables[varIndex] + "";
    }

    Bitmap.prototype.measureTextWidth = NewMeasureTextWidth;
})();