using domain.CustomPdm;
using domain.Enums;
using Xunit;

namespace CustomPdm.Tests;

// Failure round 2027-01-02: messages lost between PC and boards (busy PC, bad plug). A Read All of about 2,500 values had
// to come through without one missing, or it started from zero: at 1 lost in 500 it never ended. Now only what is
// missing is asked again. Whatever is lost, "OK" is said only when the board's check sum equals the PC's.
public class LostFramesTests
{
    private static FakePdm WithOtherValues()
    {
        var pdm = new FakePdm();
        pdm.Boards["A2"].Values[(0x1003, 2)] = BitConverter.GetBytes(4.5f);
        pdm.Boards["B"].Values[(0x1208, 3)] = BitConverter.GetBytes(55);
        return pdm;
    }

    private static void AssertReadRight(FakePdm pdm)
    {
        Assert.All(pdm.States, s => Assert.Equal(PdmStepState.Ok, s));
        foreach (var role in PdmOps.Roles) ProjectFileTests.AssertBoardHoldsThePcValues(pdm, role);
        Assert.Equal((4.5, 55), (pdm.Dev("A2").Outputs[3].CurrentLimit, pdm.Dev("B").DigitalInputs[8].DebounceTime));
    }

    private static Func<MessageCommand, byte[], bool> First(MessageCommand cmd, int n = 1) => (c, _) => c == cmd && n-- > 0;

    [Fact]
    public void AReadWithAFewValuesLostAsksOnlyForThose()
    {
        var pdm = WithOtherValues();
        var n = 0;
        pdm.Lose = (c, _) => c == MessageCommand.ReadAllRsp && ++n % 500 == 0;
        Assert.Null(pdm.Run(PdmOpKind.ReadAll));
        AssertReadRight(pdm);
        Assert.All(pdm.Boards.Values, b => Assert.Equal(1, b.Count(MessageCommand.ReadAll)));
        Assert.Equal(n / 500, pdm.Boards.Values.Sum(b => b.Count(MessageCommand.Read)));
    }

    [Theory]
    [InlineData(MessageCommand.ReadAll)]           // the request, then its first answer
    [InlineData(MessageCommand.ReadAllComplete)]
    [InlineData(MessageCommand.CheckCrc)]
    [InlineData(MessageCommand.CheckCrcRsp)]
    public void AReadGoesOnWhenOneOfItsOtherMessagesIsLost(MessageCommand cmd)
    {
        var pdm = WithOtherValues();
        pdm.Lose = First(cmd);
        Assert.Null(pdm.Run(PdmOpKind.ReadAll));
        AssertReadRight(pdm);
    }

    [Theory]
    [InlineData(MessageCommand.CheckCrc)]
    [InlineData(MessageCommand.CheckCrcRsp)]
    public void AWriteAndASaveGoOnWhenTheirCheckIsLost(MessageCommand cmd)
    {
        var pdm = WithOtherValues();
        Assert.Null(pdm.Run(PdmOpKind.ReadAll));
        pdm.Dev("A1").Outputs[2].CurrentLimit = 5.5;
        pdm.Lose = First(cmd);
        Assert.Null(pdm.Run(PdmOpKind.WriteAll));
        Assert.All(pdm.States, s => Assert.Equal(PdmStepState.Ok, s));
        pdm.Lose = First(cmd);
        Assert.Null(pdm.Run(PdmOpKind.Burn));
        Assert.All(pdm.States, s => Assert.Equal(PdmStepState.Ok, s));
        Assert.All(pdm.Boards.Values, b => Assert.Equal(1, b.Burns));
    }

    [Fact]
    public void OneInAHundredLostBothWaysTheReadStillEndsRight()
    {
        for (var seed = 1; seed <= 10; seed++)
        {
            var pdm = WithOtherValues();
            var rnd = new Random(seed);
            pdm.Lose = (_, _) => rnd.Next(100) == 0;
            Assert.Null(pdm.Run(PdmOpKind.ReadAll));
            AssertReadRight(pdm);
        }
    }
}
